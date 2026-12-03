"""Build static Pages. Real providers in production; offline fixture is never deployable."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from observatorio.assessment_history import merge as merge_assessment_history
from observatorio.inmet_forecast import collect as collect_inmet_forecast, compare_daily as compare_inmet_daily, unavailable as inmet_forecast_unavailable
from observatorio.forecast_comparison import collect as collect_models, summarize as compare_forecasts, merge_archive
from observatorio.risk_classification import classify, history_snapshot
from observatorio.multisource import build as build_multisource
from observatorio.unit_inference import annotate as annotate_units
from observatorio.dashboard import summarize as summarize_dashboard
from observatorio.analysis import summarize as summarize_analysis, forecast_snapshot
from observatorio.territorial_alignment import summarize as summarize_alignment
from observatorio.coverage import summarize as summarize_coverage
from observatorio.config import load_locations  # noqa: E402
from observatorio.alerts import AlertSourceError, fetch_alerts, normalize_alerts, unavailable_alerts, retain_valid_notices, merge_active_notices  # noqa: E402
from observatorio.bordering_notices import load_bordering, append_bordering  # noqa: E402
from observatorio.metar import MetarSourceError, fetch_metars, normalize_metars, unavailable_metars  # noqa: E402
from observatorio.history import merge_daily_publications  # noqa: E402
from observatorio.inmet_rain import collect_rain, unavailable as rain_unavailable  # noqa: E402
from observatorio.inmet_archive import collect_archive, unavailable_archive  # noqa: E402
from observatorio.cemaden import collect as collect_cemaden  # noqa: E402
from observatorio.cemaden_auth import SgaaSession  # noqa: E402
from observatorio.cemaden_rate import PedRateLimiter  # noqa: E402
from observatorio.campus_station import collect as collect_campus, empty as campus_empty  # noqa: E402
from observatorio.cemaden_sensors import collect as collect_cemaden_sensors, unavailable as sensors_unavailable  # noqa: E402
from observatorio.nasa_power import collect as collect_nasa, unavailable as nasa_unavailable  # noqa: E402
from observatorio.notice_archive import merge_notice_archive  # noqa: E402
from observatorio.analysis import moment as analysis_moment
from observatorio.inmet import CatalogError, fetch_catalog, nearby_catalog, normalize_catalog, now_utc  # noqa: E402
from observatorio.cptec import collect as collect_cptec  # noqa: E402
from observatorio.defesa_civil_sc import collect as collect_defesa  # noqa: E402
from observatorio.epagri_geo import collect as collect_epagri_geo  # noqa: E402
from observatorio.epagri_notices import collect as collect_epagri_notices  # noqa: E402
from observatorio.epagri_bulletins import collect as collect_epagri_bulletins  # noqa: E402
from observatorio.regional_quality import summarize as summarize_regional_quality  # noqa: E402
from observatorio.open_meteo import OpenMeteoClient, normalize  # noqa: E402
from observatorio.pipeline import collect  # noqa: E402
from observatorio.storage import write_json_atomic  # noqa: E402
from observatorio.system_health import summarize as summarize_system_health, MAX_BYTES as HEALTH_MAX_BYTES
from observatorio.forecast_verification import summarize as verify_forecasts, MAX_BYTES as VERIFICATION_MAX_BYTES
from observatorio.notification_context import project as project_notifications, FLAG as NOTIFICATION_FLAG, FILE_NAME as NOTIFICATION_FILE
from observatorio.dashboard_distribution import project as project_summary, FLAG as SUMMARY_FLAG, FILE_NAME as SUMMARY_FILE
from observatorio.dashboard_series import project as project_chart_series, FLAG as SERIES_FLAG, FILE_NAME as SERIES_FILE
from validate_site import validate as validate_staged_site  # noqa: E402


def checked_output(output: Path) -> Path:
    """Refuse destinations that could overwrite source or a parent of it."""
    if output.is_symlink():
        raise ValueError('Build output must not be a symbolic link')
    target=output.resolve()
    protected=[ROOT/name for name in ('src','web','scripts','tests','docs','config','.github','.git')]
    if target==ROOT or target in ROOT.parents or any(target==p or target.is_relative_to(p) for p in protected):
        raise ValueError('Build output would overwrite project source or a parent directory')
    if target.exists() and not target.is_dir():
        raise ValueError('Build output must be a directory')
    return target


def replace_output(staged: Path, output: Path) -> None:
    """Rename on the same filesystem and restore the previous site on failure."""
    backup=staged.parent/'previous-site'
    had_previous=output.exists()
    if had_previous:
        output.replace(backup)
    try:
        staged.replace(output)
    except OSError:
        if had_previous:
            backup.replace(output)
        raise


class FixtureClient:
    def __init__(self, fixture: Path):
        self.raw = json.loads(fixture.read_text(encoding="utf-8"))

    def fetch(self, location):
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        return normalize(location, self.raw, stamp)


def fetch_previous_json(base_url: str, path: str, *, max_bytes: int = 3_000_000) -> dict | None:
    """Retrieve prior published state; 404 means first publication, other errors fail closed."""
    parsed = urlparse(base_url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Previous site must be a public HTTPS address")
    if not path.startswith("data/") or ".." in path:
        raise ValueError("Invalid previous data path")
    address = urljoin(base_url.rstrip("/") + "/", path)
    for attempt in range(3):
        # Re-read a different CDN key after a transient error; never silently
        # initialize an empty history when the previous publication is required.
        target = address if not attempt else address+'?retry='+str(time.monotonic_ns())
        request = Request(target, headers={"Accept": "application/json", "Cache-Control":"no-cache",
                                         "User-Agent": "criseclimatica-history-merge/0.3"})
        try:
            with urlopen(request, timeout=12) as response:
                content = response.read(max_bytes + 1)
                if len(content) > max_bytes:
                    raise ValueError(f"Previous {path} exceeds safety limit")
            data = json.loads(content.decode("utf-8"))
            if not isinstance(data, dict) or data.get("fixture_mode"):
                raise ValueError("Invalid or synthetic previous data")
            return data
        except HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code not in (429,500,502,503,504) or attempt==2:
                raise RuntimeError(f"Previous {path} not accessible: HTTP {exc.code}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            if attempt==2:
                raise RuntimeError(f"Previous {path} unavailable; refusing possible history loss") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Previous {path} invalid; refusing possible history loss") from exc
        time.sleep(attempt+1)


def station_catalog_for_build(
    locations: list[dict], previous: dict | None, fixture: Path | None,
    conventional_fixture: Path | None = None,
) -> dict:
    """Refresh station METADATA daily, without blocking forecast publication on outages."""
    prior_ok = (
        isinstance(previous, dict)
        and previous.get("schema_version") == 1
        and previous.get("kind") == "station_catalog_metadata_not_measurements"
        and previous.get("source", {}).get("id") == "inmet"
        and isinstance(previous.get("locations"), list)
        and {item.get("location_id") for item in previous["locations"] if isinstance(item, dict)} == {loc["id"] for loc in locations}
    )
    stamp = now_utc()
    age = None
    if prior_ok:
        try:
            prior_dt = datetime.fromisoformat(previous["retrieved_at"].replace("Z", "+00:00"))
            if prior_dt.tzinfo is None:
                raise ValueError("Timestamp has no timezone")
            age = datetime.now(timezone.utc) - prior_dt.astimezone(timezone.utc)
        except (ValueError, TypeError, KeyError, AttributeError):
            prior_ok = False

    if fixture is None and prior_ok and timedelta(0) <= age < timedelta(hours=24):
        return {**previous, "catalog_status": "cached"}
    try:
        raw = json.loads(fixture.read_text(encoding="utf-8")) if fixture else None
        stations = normalize_catalog(raw) if fixture else fetch_catalog()
        conventional_status = "available"
        try:
            if conventional_fixture:
                conventional = normalize_catalog(json.loads(conventional_fixture.read_text(encoding="utf-8")), network_type="convencional")
            elif fixture:
                conventional = []
                conventional_status = "not_tested"
            else:
                conventional = fetch_catalog(network="M")
        except (CatalogError, OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Conventional INMET catalog unavailable: {type(exc).__name__}", file=sys.stderr)
            conventional = []
            conventional_status = "unavailable"
        result = nearby_catalog(locations, stations + conventional, stamp)
        result["catalog_status"] = "available"
        result["conventional_catalog_status"] = conventional_status
        result["catalog_reference_pages"] = {
            "automatic": "https://portal.inmet.gov.br/paginas/catalogoaut",
            "conventional": "https://portal.inmet.gov.br/paginas/catalogoman",
            "historical": "https://bdmep.inmet.gov.br/",
        }
        return result
    except (CatalogError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"INMET automatic station catalog unavailable: {type(exc).__name__}", file=sys.stderr)
        if prior_ok and timedelta(0) <= age <= timedelta(days=7):
            return {**previous, "catalog_status": "stale"}
        return {
            "schema_version": 1, "kind": "station_catalog_metadata_not_measurements",
            "source": {"id": "inmet", "name": "INMET", "url": "https://apitempo.inmet.gov.br/estacoes/T"},
            "retrieved_at": None, "catalog_status": "unavailable", "conventional_catalog_status": "unavailable", "locations": [],
        }


def build(
    output: Path, fixture: Path | None = None, *, previous_url: str | None = None,
    station_fixture: Path | None = None, alerts_fixture: Path | None = None, metar_fixture: Path | None = None,
    conventional_fixture: Path | None = None,
) -> tuple[int, int]:
    output=checked_output(output)
    if fixture is None and any(value is not None for value in (station_fixture, alerts_fixture, metar_fixture, conventional_fixture)):
        raise ValueError("Provider fixtures can only be used in a synthetic offline build")
    locations = load_locations(ROOT / "config" / "locations.json")
    bordering_places = load_bordering(ROOT / "config" / "araquari_limitrofes.json")
    client = FixtureClient(fixture) if fixture is not None else OpenMeteoClient()

    # Never use live site state in an offline fixture build.
    previous_multisource = None
    previous_model_archive = None
    previous_assessment_history = None
    previous_dashboard_history = None
    previous_forecast = None
    previous_history = None
    previous_stations = None
    previous_notices = None
    previous_alerts = None
    previous_inmet_forecast = None
    previous_nasa = None
    previous_defesa = None
    previous_inmet_archive = None
    previous_epagri_geo = None
    previous_epagri_notices = None
    previous_epagri_bulletins = None
    previous_health = None
    previous_health_unavailable = False
    previous_verification = None
    previous_verification_unavailable = False
    if previous_url and fixture is None:
        previous_history = fetch_previous_json(previous_url, "data/history.json")
        previous_overview = fetch_previous_json(previous_url, "data/latest.json", max_bytes=800_000)
        if previous_overview and previous_overview.get("forecast_verification_published") is True:
            try:
                previous_verification = fetch_previous_json(previous_url, "data/forecast_verification.json", max_bytes=VERIFICATION_MAX_BYTES)
                previous_verification_unavailable = previous_verification is None
            except (RuntimeError, ValueError):
                previous_verification_unavailable = True
                print("Forecast verification history unavailable; continuity interrupted", file=sys.stderr)
        if previous_overview and previous_overview.get("system_health_published") is True:
            try:
                previous_health = fetch_previous_json(previous_url, "data/system_health.json", max_bytes=HEALTH_MAX_BYTES)
                previous_health_unavailable = previous_health is None
            except (RuntimeError, ValueError):
                previous_health_unavailable = True
                print("System health history unavailable; diagnostic continuity interrupted", file=sys.stderr)
        if previous_history is None and previous_overview and previous_overview.get("model_history_published") is True:
            raise RuntimeError("Previous model history missing; refusing history loss")
        previous_notices = fetch_previous_json(previous_url, "data/notice_history.json", max_bytes=2_000_000)
        if previous_notices is None and previous_overview and previous_overview.get("notice_archive_published") is True:
            raise RuntimeError("Previous notice archive missing after prior publication; refusing history loss")
        try:
            previous_dashboard_history = fetch_previous_json(previous_url, "data/observation_history.json", max_bytes=3_000_000)
            if previous_dashboard_history is None and previous_overview and previous_overview.get("observation_history_published"):
                raise RuntimeError("Published observation history is missing; preserving previous publication")
        except (RuntimeError, ValueError):
            if previous_overview and previous_overview.get("observation_history_published"):
                raise
            print("Observation history not yet available; first dashboard publication", file=sys.stderr)
        try:
            previous_assessment_history = fetch_previous_json(previous_url, "data/assessment_history.json", max_bytes=3_000_000)
            if previous_assessment_history is None and previous_overview and previous_overview.get("assessment_history_published"):
                raise RuntimeError("Published assessment history is missing; preserving previous publication")
        except (RuntimeError, ValueError):
            if previous_overview and previous_overview.get("assessment_history_published"):
                raise
            print("Assessment history not yet available; first publication", file=sys.stderr)
        previous_multisource = fetch_previous_json(previous_url, "data/multisource_history.json", max_bytes=16_000_000)
        if previous_multisource is None and previous_overview and previous_overview.get("multisource_history_published"):
            raise RuntimeError("Published multisource history missing; preserving previous publication")
        previous_model_archive = fetch_previous_json(previous_url, "data/model_forecast_history.json", max_bytes=5_000_000)
        if previous_model_archive is None and previous_overview and previous_overview.get("model_comparison_archive_published"):
            raise RuntimeError("Published model archive missing; refusing forecast history loss")
        # Optional bounded previous forecast; missing state means no revision claim.
        try:
            previous_forecast = fetch_previous_json(previous_url, "data/forecast_snapshot.json", max_bytes=1_000_000)
        except (RuntimeError, ValueError) as exc:
            print(f"Previous forecast comparison unavailable: {type(exc).__name__}", file=sys.stderr)
        # NASA caching is optional and never replaces the required history workflow.
        try:
            previous_nasa = fetch_previous_json(previous_url, "data/nasa_power.json", max_bytes=100_000)
        except (RuntimeError, ValueError) as exc:
            print(f"Previous NASA model unavailable: {type(exc).__name__}", file=sys.stderr)
        # Optional source-state cache is deliberately not a history database.
        for filename, label in (("data/defesa_civil_sc.json", "Defesa Civil"),
                                ("data/inmet_archive.json", "INMET annual"),
                                ("data/epagri_geo.json", "Epagri stations"),
                                ("data/epagri_notices.json", "Epagri advisories"),
                                ("data/epagri_bulletins.json", "Epagri forecast bulletins")):
            try:
                old = fetch_previous_json(previous_url, filename, max_bytes=450_000)
                if label == "Defesa Civil":
                    previous_defesa = old
                elif label == "INMET annual":
                    previous_inmet_archive = old
                elif label == "Epagri stations":
                    previous_epagri_geo = old
                elif label == "Epagri advisories":
                    previous_epagri_notices = old
                elif label == "Epagri forecast bulletins":
                    previous_epagri_bulletins = old
            except (RuntimeError, ValueError) as exc:
                print(f"Previous {label} cache unavailable: {type(exc).__name__}", file=sys.stderr)
        for path, label in (("data/alerts.json", "notices"), ("data/inmet_forecast.json", "forecast")):
            try:
                old = fetch_previous_json(previous_url, path, max_bytes=6_000_000 if label == "notices" else 100_000)
                if label == "notices": previous_alerts = old
                else: previous_inmet_forecast = old
            except (RuntimeError, ValueError) as exc:
                print(f"Previous INMET {label} cache unavailable: {type(exc).__name__}", file=sys.stderr)
        # A metadata outage should not disable the weather and history updates.
        try:
            previous_stations = fetch_previous_json(previous_url, "data/stations.json", max_bytes=800_000)
        except (RuntimeError, ValueError) as exc:
            print(f"Previous stations not available: {exc}", file=sys.stderr)

    manifest, details = collect(locations, client, allow_empty=True)
    if fixture is not None:
        manifest["fixture_mode"] = True

    manifest["model_history_published"] = True
    history = merge_daily_publications(previous_history, manifest, details)
    if fixture is not None and station_fixture is None:
        station_fixture = ROOT / "tests" / "fixtures" / "inmet_catalog.json"
    if fixture is not None and conventional_fixture is None:
        conventional_fixture = ROOT / "tests" / "fixtures" / "inmet_conventional.json"
    stations = station_catalog_for_build(locations, previous_stations, station_fixture, conventional_fixture)
    stamp = now_utc()
    if fixture is not None:
        alert_raw = json.loads((alerts_fixture or ROOT / "tests" / "fixtures" / "inmet_alerts.json").read_text(encoding="utf-8"))
        metar_raw = json.loads((metar_fixture or ROOT / "tests" / "fixtures" / "metar.json").read_text(encoding="utf-8"))
        alerts = append_bordering(normalize_alerts(alert_raw, locations, stamp), previous=None, places=bordering_places, stamp=stamp, raw=alert_raw)
        observations = normalize_metars(metar_raw, locations, stamp)
    else:
        try:
            alert_raw = fetch_alerts()
            alerts = merge_active_notices(normalize_alerts(alert_raw, locations, stamp), previous_alerts, locations, stamp)
            alerts = append_bordering(alerts, previous=previous_alerts, places=bordering_places, stamp=stamp, raw=alert_raw)
        except (AlertSourceError, OSError, ValueError, TypeError) as exc:
            print(f"INMET notices unavailable: {type(exc).__name__}", file=sys.stderr)
            alerts = retain_valid_notices(previous_alerts, locations, stamp)
            alerts = append_bordering(alerts, previous=previous_alerts, places=bordering_places, stamp=stamp, raw=None)
        try:
            observations = normalize_metars(fetch_metars(), locations, stamp)
        except (MetarSourceError, OSError, ValueError, TypeError) as exc:
            print(f"Aviation METAR unavailable: {type(exc).__name__}", file=sys.stderr)
            observations = unavailable_metars(locations, stamp)
    manifest["official_alerts_integrated"] = alerts["status"] == "available"
    notice_history = merge_notice_archive(previous_notices, alerts, now=analysis_moment(stamp))
    manifest["notice_archive_published"] = True
    # Never query authenticated station readings during synthetic fixture builds.
    rain = rain_unavailable(locations, stamp, "fixture_mode") if fixture is not None else collect_rain(locations, stations, stamp)
    # Historical archive is an official but DELAYED observation product.
    # It never populates the current gauge panel and never downloads in a fixture build.
    archive = (unavailable_archive(stamp, "fixture_mode") if fixture is not None else
               collect_archive(locations, stations, stamp, previous=previous_inmet_archive))
    # NASA is a separate gridded *estimate*, not an alternative INMET gauge.
    # Keep one reference point to avoid querying the same coarse NASA grid cell repeatedly.
    primary = next((place for place in locations if place["id"] == "araquari"), locations[0])
    nasa = (nasa_unavailable(primary, stamp, "fixture_mode") if fixture is not None else
            collect_nasa(primary, stamp, previous_nasa))
    if fixture is not None:
        cemaden = collect_cemaden(locations, stamp, token="")
        cemaden["status"] = "fixture_mode"
        cemaden["diagnostic"] = "synthetic_build_no_provider_queries"
        cemaden_sensors = sensors_unavailable(locations, stamp, "fixture_mode")
    else:
        # Share one ephemeral JWT and one conservative rate limit across PED
        # rainfall and regional multi-sensor queries. Never publish credentials.
        email = os.environ.get("CEMADEN_PED_EMAIL", "")
        password = os.environ.get("CEMADEN_PED_PASSWORD", "")
        ped_session = SgaaSession(email, password) if email and password else None
        ped_limiter = PedRateLimiter(limit=9, window=61.0)
        cemaden = collect_cemaden(locations, stamp, session=ped_session,
                                  on_request=ped_limiter.acquire)
        cemaden_sensors = collect_cemaden_sensors(locations, stamp, session=ped_session,
                                                 on_request=ped_limiter.acquire)
    cemaden_sensors = annotate_units(cemaden_sensors)
    campus = campus_empty(stamp, "fixture_mode") if fixture is not None else collect_campus(stamp, previous_rain=(previous_multisource or {}).get("campus_rain_archive"))
    print("Campus IFC station:", campus["status"])
    # Both sources publish forecasts/publications, not fresh station observations.
    cptec_fixture = (ROOT / "tests" / "fixtures" / "cptec.xml").read_bytes() if fixture is not None else None
    cptec = collect_cptec(locations, stamp, fixture=cptec_fixture)
    defensa_fixture = ({"alerta_publicado": (ROOT / "tests" / "fixtures" / "defesa_sc.xml").read_text(encoding="utf-8")}
                       if fixture is not None else None)
    defesa_sc = collect_defesa(locations, stamp, fixture=defensa_fixture, previous=previous_defesa)
    epagri_geo_fixture = (json.loads((ROOT / "tests" / "fixtures" / "epagri_gis.json").read_text(encoding="utf-8"))
                          if fixture is not None else None)
    epagri_notices_fixture = ((ROOT / "tests" / "fixtures" / "epagri_notices.xml").read_bytes()
                              if fixture is not None else None)
    epagri_geo = collect_epagri_geo(locations, stamp, previous=previous_epagri_geo, fixture=epagri_geo_fixture)
    epagri_notices = collect_epagri_notices(stamp, previous=previous_epagri_notices,
                                            fixture=epagri_notices_fixture)
    epagri_bulletins_fixture = ((ROOT / "tests" / "fixtures" / "epagri_bulletins.xml").read_bytes()
                               if fixture is not None else None)
    epagri_bulletins = collect_epagri_bulletins(stamp, previous=previous_epagri_bulletins,
                                                fixture=epagri_bulletins_fixture)
    regional_quality = summarize_regional_quality(locations, archive, nasa, epagri_geo, stamp)
    manifest["publication_status"] = "complete" if len(details) == len(locations) else "partial"
    # Preserve the last publication if neither forecasts nor a live operational
    # source can be refreshed. Metadata and old annual archives do not qualify.
    coverage = summarize_coverage(locations, manifest, cemaden, cemaden_sensors, observations, stamp)
    print(f"Provider status: open_meteo={manifest['available_locations']}/{len(locations)} "
          f"alerts={alerts['status']} metar={observations['status']} "
          f"inmet_rain={rain['status']} nasa={nasa['status']} cemaden={cemaden['status']} "
          f"cemaden_sensors={cemaden_sensors['status']} "
          f"cptec={cptec['status']} defesa_sc={defesa_sc['status']} "
          f"inmet_archive={archive['status']} epagri_geo={epagri_geo['status']} "
          f"epagri_notices={epagri_notices['status']} "
          f"epagri_bulletins={epagri_bulletins['status']} "
          f"regional_quality={regional_quality['status']}")
    metar_codes = ",".join(row["icao"] for row in observations.get("stations", []))
    print(f"Station coverage: cemaden_rain={sum(len(row.get('stations', [])) for row in cemaden.get('locations', []))} "
          f"cemaden_sensors_regional={len(cemaden_sensors.get('stations', []))} "
          f"cemaden_sensors_selected={sum(len(row.get('stations', [])) for row in cemaden_sensors.get('locations', []))} "
          f"metar={len(observations.get('stations', []))}/{len(observations.get('queried_stations', []))} "
          f"metar_codes={metar_codes or 'none'}")
    alignment = summarize_alignment(locations, details, cemaden, cemaden_sensors, observations, stamp)
    print(f"Territorial alignment: municipalities={len(locations)} "
          f"three_sources_nearby={sum(row['coverage_status'] == 'three_sources_nearby' for row in alignment['locations'])} "
          f"potential_temperature_triads={sum(bool(item['potential_common_variables']) for row in alignment['locations'] for item in row['candidate_triads'])}")
    model_records = collect_models(primary, now_utc(), fixture=fixture is not None)
    inmet_forecast = (inmet_forecast_unavailable(now_utc(), "fixture_mode") if fixture is not None else
                      collect_inmet_forecast(now_utc(), previous=previous_inmet_forecast))
    inmet_forecast = compare_inmet_daily(inmet_forecast, details.get("araquari", {}))
    print("INMET municipal forecast:", inmet_forecast["status"])
    operational = (alerts, observations, rain, cemaden, cemaden_sensors, cptec,
                   epagri_notices, epagri_bulletins, campus, inmet_forecast)
    if not details and not any(r.get("status") == "available" for r in model_records) and not any(feed.get("status") in ("available", "partial", "no_recent_notices", "no_recent_bulletins")
                               for feed in operational):
        raise RuntimeError("All operational sources failed; preserving previous publication")

    stamp = now_utc()
    manifest["generated_at"] = stamp
    analysis = summarize_analysis(locations, details, cemaden, observations, alerts, cptec,
                                  stamp, previous=previous_forecast, sensors=cemaden_sensors)
    dashboard, observation_history = summarize_dashboard(analysis, details, epagri_notices,
        epagri_bulletins, defesa_sc, stamp, previous_history=previous_dashboard_history, sensors=cemaden_sensors,
        official_alert_feed=alerts, bordering_places=bordering_places)
    # Anchor uncertain notice lifetimes to the archived source revision, not
    # to each successful recapture or to a new publication clock.
    archived_notices = {r['id']: r for r in notice_history.get('records', [])}
    for notice in dashboard.get('inmet_context', {}).get('notices', []):
        old = archived_notices.get(notice.get('id'), {})
        same_revision = bool(old) and old.get('revision') == notice.get('revision')
        notice['revision_tracking'] = 'archive' if same_revision else 'unavailable'
        notice['revision_first_seen_at'] = (old.get('revision_first_seen_at') or old.get('first_seen_at')) if same_revision else None
    comparison = compare_forecasts(details.get('araquari', {}), model_records, cptec, stamp)
    comparison['inmet'] = inmet_forecast
    model_archive = merge_archive(previous_model_archive, comparison)
    inmet_forecast['publication_at'] = stamp
    comparison['inmet'] = inmet_forecast
    dashboard['forecast_comparison'] = comparison
    synthesis, multisource_history, selected_detail = build_multisource(dashboard,
        next(r for r in analysis['locations'] if r['location_id'] == 'araquari'), campus,
        cemaden_sensors, comparison, inmet_forecast, epagri_bulletins, stamp, previous_multisource, forecast_archive=previous_model_archive,
        supplemental={'inmet_rain':rain,'point':primary,'defesa':defesa_sc})
    verification = verify_forecasts(comparison, multisource_history, stamp, previous=previous_verification,
        previous_unavailable=previous_verification_unavailable, fixture=fixture is not None)
    manifest['forecast_verification_published'] = True
    print(f"Forecast verification: {verification['recovery_status']}; captures={len(verification['captures'])} metrics={len(verification['metrics'])}")
    synthesis['unit_inference'] = cemaden_sensors.get('unit_inference', [])
    campus['history'] = synthesis['campus_history']
    campus['context'] = synthesis['campus_context']
    if fixture is None:
        rain_context=campus['context'].get('rain_reconstruction',{})
        print('IFC rain coverage:', rain_context.get('status'), rain_context.get('diagnostics'),
              [{k:r.get(k) for k in ('hours','covered_minutes','validated_minutes','estimated_minutes','quality')} for r in rain_context.get('windows',[])])
        print('IFC sensor quality:', campus.get('quality',{}).get('status'),
              {k:{'confirmed':campus.get('quality',{}).get('confirmed',{}).get(k,0),'unknown':campus.get('quality',{}).get('unknown',{}).get(k,0),'rejected':n} for k,n in campus.get('quality',{}).get('rejected',{}).items()})
    dashboard['synthesis'] = synthesis
    dashboard['forecast'] = synthesis['selected_forecast']
    dashboard['forecast_series'] = selected_detail['hourly']
    dashboard['method_version'] = synthesis['method_version']
    classification = classify(dashboard, selected_detail, stamp)
    dashboard['risk_classification'] = classification
    system_health = summarize_system_health(manifest, details, {
        'inmet_notices': alerts, 'inmet_forecast': inmet_forecast, 'inmet_rain': rain,
        'inmet_archive': archive, 'inmet_catalog': stations, 'cemaden_rain': cemaden,
        'cemaden_sensors': cemaden_sensors, 'metar': observations, 'cptec': cptec,
        'epagri_geo': epagri_geo, 'epagri_notices': epagri_notices,
        'epagri_bulletins': epagri_bulletins, 'defesa_sc': defesa_sc, 'nasa_power': nasa,
    }, comparison, campus, classification, stamp, previous=previous_health,
        previous_unavailable=previous_health_unavailable, fixture=fixture is not None)
    manifest['system_health_published'] = True
    synthesis['source_limitations']=[{'id':r['id'],'status':r['status']} for r in system_health['sources']
        if r['id'] in ('open_meteo','cemaden_rain','cemaden_sensors','campus_ifc','inmet_notices','inmet_forecast',
                       'inmet_rain','defesa_sc','epagri_notices')
        and r['status'] in ('partial','stale','unavailable','not_configured','access_restricted','unknown')]
    # Freshness of all eight variables still cannot establish BME quality.
    campus_metrics=campus.get('metrics',{})
    if campus.get('status')=='available' and (
            not all(campus_metrics.get(key,{}).get('fresh_at_collection')
                    for key in ('temperature','humidity','pressure','rain_daily','rain_intensity','wind_avg','wind_gust','wind_direction_deg'))
            or not all((campus_metrics.get(key,{}).get('latest') or {}).get('instrument_quality')=='confirmed'
                       for key in ('temperature','humidity','pressure'))):
        if not any(r['id']=='campus_ifc' for r in synthesis['source_limitations']):
            synthesis['source_limitations'].append({'id':'campus_ifc','status':'partial'})
    synthesis['risk_classification'] = classification
    multisource_history['assessments'][-1]['risk_classification'] = history_snapshot(classification)
    manifest['multisource_history_published'] = True
    manifest['model_comparison_archive_published'] = True
    assessment_history = merge_assessment_history(previous_assessment_history, dashboard, stamp)
    dashboard["alert_history"] = {
        "episodes": list(reversed(assessment_history["episodes"][-12:])),
        "notices": list(reversed(assessment_history["notices"][-30:])) + [
            {**row, "source":"INMET"} for row in notice_history.get("records", [])
            if "araquari" in row.get("municipality_ids", [])][:30],
        "duration_note": assessment_history["duration_note"],
    }
    manifest["assessment_history_published"] = True
    manifest["observation_history_published"] = True
    snapshot = forecast_snapshot(details, stamp)
    if fixture is not None:
        comparison["fixture_mode"] = True
        model_archive["fixture_mode"] = True
        assessment_history["fixture_mode"] = True
        dashboard["fixture_mode"] = True
        observation_history["fixture_mode"] = True
        analysis["fixture_mode"] = True
        snapshot["fixture_mode"] = True
    print(f"Advisory synthesis: primary={analysis['primary_location_id']} "
          f"municipalities={len(analysis['locations'])} "
          f"comparable_revisions={sum(row['revision']['status'] == 'comparable_publications' for row in analysis['locations'])}")
    print(f"Araquari dashboard: level={classification['level'] or 'not_determined'} "
          f"method={classification['method_version']} missing={','.join(system_health['risk']['missing_requirements']) or 'none'} "
          f"epagri_evidence={len(dashboard['assessment']['evidence'])} "
          f"gauges={dashboard['gauge_distribution']['station_count']} observations_history={len(observation_history['records'])}")
    notification_context = project_notifications(dashboard)
    manifest[NOTIFICATION_FLAG] = True
    dashboard_summary=project_summary(dashboard)
    manifest[SUMMARY_FLAG]=True
    dashboard_series=project_chart_series(dashboard)
    manifest[SERIES_FLAG]=True
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="observatorio-build-", dir=output.parent) as temp:
        staged = Path(temp) / "site"
        shutil.copytree(ROOT / "web", staged)
        data = staged / "data"
        def publish_json(path, payload):
            # Artifact identity is independent from collection/measurement age.
            write_json_atomic(path, {**payload, 'publication_at': stamp})
        publish_json(data / "multisource_history.json", multisource_history)
        publish_json(data / "inmet_forecast.json", inmet_forecast)
        publish_json(data / "forecast_comparison.json", comparison)
        publish_json(data / "forecast_verification.json", verification)
        publish_json(data / "model_forecast_history.json", model_archive)
        publish_json(data / "assessment_history.json", assessment_history)
        publish_json(data / "dashboard.json", dashboard)
        publish_json(data / NOTIFICATION_FILE, notification_context)
        publish_json(data / SUMMARY_FILE, dashboard_summary)
        publish_json(data / SERIES_FILE, dashboard_series)
        publish_json(data / "system_health.json", system_health)
        publish_json(data / "observation_history.json", observation_history)
        publish_json(data / "analysis.json", analysis)
        publish_json(data / "forecast_snapshot.json", snapshot)
        publish_json(data / "territorial_alignment.json", alignment)
        publish_json(data / "coverage.json", coverage)
        publish_json(data / "latest.json", manifest)
        publish_json(data / "history.json", history)
        publish_json(data / "stations.json", stations)
        publish_json(data / "alerts.json", alerts)
        publish_json(data / "observations.json", observations)
        publish_json(data / "notice_history.json", notice_history)
        publish_json(data / "rain_gauges.json", rain)
        publish_json(data / "nasa_power.json", nasa)
        publish_json(data / "cemaden.json", cemaden)
        publish_json(data / "cemaden_sensors.json", cemaden_sensors)
        publish_json(data / "campus_station.json", campus)
        publish_json(data / "cptec.json", cptec)
        publish_json(data / "defesa_civil_sc.json", defesa_sc)
        publish_json(data / "inmet_archive.json", archive)
        publish_json(data / "epagri_geo.json", epagri_geo)
        publish_json(data / "epagri_notices.json", epagri_notices)
        publish_json(data / "epagri_bulletins.json", epagri_bulletins)
        publish_json(data / "regional_quality.json", regional_quality)
        for slug, record in details.items():
            publish_json(data / "places" / (slug + ".json"), record)
        (staged / ".nojekyll").write_text("", encoding="utf-8")
        validate_staged_site(staged,fixture=fixture is not None)
        replace_output(staged,output)
    return len(details), len(locations)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build weather observatory static pages")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--fixture", type=Path, default=None, help="Offline synthetic provider response, never deploy")
    parser.add_argument("--stations-fixture", type=Path, default=None, help="Offline INMET automatic catalogue fixture")
    parser.add_argument("--conventional-fixture", type=Path, default=None, help="Offline INMET conventional catalogue fixture")
    parser.add_argument("--previous-url", type=str, default=None, help="Prior GitHub Pages site for rolling history")
    parser.add_argument("--alerts-fixture", type=Path, default=None, help="INMET alerts sample for offline build only")
    parser.add_argument("--metar-fixture", type=Path, default=None, help="METAR sample for offline build only")
    args = parser.parse_args()
    try:
        count, total = build(args.output, args.fixture, previous_url=args.previous_url, station_fixture=args.stations_fixture, conventional_fixture=args.conventional_fixture, alerts_fixture=args.alerts_fixture, metar_fixture=args.metar_fixture)
    except Exception as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"Built site for {count}/{total} locations at {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

