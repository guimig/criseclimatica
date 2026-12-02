"""Bounded operational observations; never an official warning or risk score."""
from __future__ import annotations

from datetime import timedelta
from zoneinfo import ZoneInfo

from .analysis import iso, moment
from .instrument_quality import quality
from .campus_station import METRICS, MAX_AGE_MINUTES
from .publication_cadence import summarize_cadence, validate_cadence

KIND = "araquari_system_health_not_meteorological_risk"
KEEP_DAYS = 30
MAX_BYTES = 350_000
TZ = ZoneInfo("America/Sao_Paulo")
SOURCE_IDS = (
    "open_meteo", "ecmwf", "gfs", "inmet_notices", "inmet_forecast",
    "inmet_rain", "inmet_archive", "inmet_catalog", "cemaden_rain",
    "cemaden_sensors", "campus_ifc", "metar", "cptec", "epagri_geo",
    "epagri_notices", "epagri_bulletins", "defesa_sc", "nasa_power",
)
STATUSES = frozenset((
    "available", "partial", "cached", "stale", "unavailable", "not_configured",
    "access_restricted", "no_recent_data", "no_recent_reports", "no_recent_notices",
    "no_recent_bulletins", "no_recent_publications", "no_nearby_catalog_stations",
    "no_nearby_stations", "fixture_mode", "unknown",
))
DIRECT = frozenset(("available", "partial", "no_recent_data", "no_recent_reports",
                    "no_recent_notices", "no_recent_bulletins", "no_recent_publications"))
FAILURES = frozenset(("unavailable", "stale", "access_restricted"))
ATTEMPT_STATES = frozenset(("not_attempted", "attempted", "cache_reused", "retry_deferred"))
DOWNLOAD_OUTCOMES = frozenset(("parsed", "no_local_stations", "download_failed", "parse_failed"))


def clock(value, now):
    t = moment(value)
    return iso(t) if t and t <= now else None


def latest(values, now):
    return max((t for value in values if (t := clock(value, now))), default=None)


def nonnegative(value):
    return value if type(value) is int and value >= 0 else 0


def risk_summary(classification, stamp):
    now = moment(stamp)
    missing = []
    for row in classification.get("requirements", []):
        expiry = moment(row.get("valid_until"))
        if not row.get("available") or not expiry or expiry <= now:
            missing.append(row["id"])
    return {
        "level": classification.get("level"),
        "method_version": classification.get("method_version"),
        "basis": classification.get("basis"),
        "valid_until": classification.get("valid_until"),
        "missing_requirements": sorted(set(missing)),
        "requirement_count": len(classification.get("requirements", [])),
    }


def _coverage(numerator, denominator, unit):
    return {"available": nonnegative(numerator), "expected": nonnegative(denominator), "unit": unit}


def collect_rows(manifest, details, feeds, comparison, campus, stamp, *, fixture=False):
    """Keep only allowlisted timestamps/counts; never copy provider diagnostics or credentials.

    Checked_at is the adapter's evaluation clock, not proof of an HTTP attempt.
    The source's reported reference is not necessarily a measurement or model run.
    """
    now = moment(stamp)
    if not now:
        raise ValueError("Invalid system health clock")
    rows = {}

    def add(key, feed, *, status=None, reference=None, reference_kind=None,
            coverage=None, success=None):
        raw = status or feed.get("status")
        state = "fixture_mode" if fixture else raw if raw in STATUSES else "unknown"
        checked = latest((feed.get("checked_at"), feed.get("last_attempt_at"),
                          feed.get("retrieved_at"), feed.get("collected_at")), now)
        direct = state in DIRECT
        # Cached/stale products retain original retrieval time, not the new check.
        last_success = latest((feed.get("last_successful_check"), feed.get("last_success_at"),
                               feed.get("retrieved_at"), success,
                               checked if direct else None), now) if not fixture else None
        ref = clock(reference, now)
        attempt_state = feed.get("archive_fetch_state") if key == "inmet_archive" else feed.get("attempt_state")
        outcome = feed.get("last_download_outcome") if key == "inmet_archive" else None
        next_attempt = moment(feed.get("next_archive_attempt_at") if key == "inmet_archive" else feed.get("next_attempt_at"))
        rows[key] = {
            "id": key, "status": state, "evaluated_at": checked,
            "attempt_state": attempt_state if not fixture and attempt_state in ATTEMPT_STATES else None,
            "next_attempt_at": iso(next_attempt) if not fixture and next_attempt and next_attempt > now else None,
            "last_download_outcome": outcome if not fixture and outcome in DOWNLOAD_OUTCOMES else None,
            "reported_attempt_at": clock(feed.get("last_attempt_at"), now) if not fixture else None,
            "last_successful_check_at": last_success,
            "reference_at": ref, "reference_kind": reference_kind if ref else None,
            "reference_age_minutes": round((now - moment(ref)).total_seconds()/60, 1) if ref else None,
            "coverage": coverage, "consecutive_failed_publications": 0,
        }

    model_count = nonnegative(manifest.get("available_locations"))
    total = nonnegative(manifest.get("total_locations"))
    model_ref = (details.get("araquari", {}).get("current") or {}).get("time")
    model_collected = latest((r.get("collected_at") for r in details.values()), now)
    add("open_meteo", {"collected_at": model_collected},
        status="available" if total and model_count == total else "partial" if model_count else "unavailable",
        reference=model_ref, reference_kind="araquari_model_reference",
        coverage=_coverage(model_count, total, "locations"))
    models = {r.get("id"): r for r in comparison.get("records", [])}
    for key, identifier in (("ecmwf", "ecmwf_ifs025"), ("gfs", "ncep_gfs_global")):
        row = models.get(identifier, {})
        add(key, row, reference=row.get("model_run_at"), reference_kind="model_run")
    rain = feeds["cemaden_rain"]
    local_rain = next((r for r in rain.get("locations", []) if r.get("location_id") == "araquari"), {})
    local_gauges = local_rain.get("stations", [])
    sensors = feeds["cemaden_sensors"]
    metar = feeds["metar"]
    inmet_rain = feeds["inmet_rain"]
    refs = {
        "cemaden_rain": (latest((r.get("observed_at") for r in local_gauges), now), "araquari_observation"),
        "cemaden_sensors": (latest((v.get("observed_at") for r in sensors.get("stations", [])
                                    for v in r.get("readings", [])), now), "regional_observation"),
        "metar": (latest((r.get("observed_at") for r in metar.get("stations", [])), now), "regional_observation"),
        "inmet_rain": (latest((r.get("observed_at") for r in inmet_rain.get("stations", [])), now), "regional_observation"),
        "inmet_forecast": (feeds["inmet_forecast"].get("issued_at"), "forecast_issue"),
        "inmet_archive": (feeds["inmet_archive"].get("latest_observation_at"), "delayed_regional_observation"),
        "defesa_sc": (latest((r.get("published_at") for r in feeds["defesa_sc"].get("publications", [])), now), "official_publication"),
        "epagri_notices": (latest((r.get("published_at") for r in feeds["epagri_notices"].get("notices", [])), now), "notice_publication"),
        "epagri_bulletins": (latest((r.get("published_at") for r in feeds["epagri_bulletins"].get("bulletins", [])), now), "bulletin_publication"),
        "inmet_catalog": (feeds["inmet_catalog"].get("retrieved_at"), "metadata_retrieval"),
        "epagri_geo": (feeds["epagri_geo"].get("retrieved_at"), "metadata_retrieval"),
    }
    for key in SOURCE_IDS:
        if key in rows or key == "campus_ifc":
            continue
        feed = feeds[key]
        ref, kind = refs.get(key, (None, None))
        status = feed.get("catalog_status") if key == "inmet_catalog" else None
        counts = None
        if key == "metar":
            counts = _coverage(len(metar.get("stations", [])), len(metar.get("queried_stations", [])), "aerodromes")
        elif key == "cptec":
            locations = feed.get("locations", [])
            counts = _coverage(sum(r.get("status") == "available" for r in locations), len(locations), "locations")
        add(key, feed, status=status, reference=ref, reference_kind=kind, coverage=counts)
    reconstruction = campus.get("context", {}).get("rain_reconstruction", {})
    window = next((r for r in reconstruction.get("windows", []) if r.get("hours") == 24), {})
    campus_ref = latest(((r.get("latest") or {}).get("time") for r in campus.get("metrics", {}).values()), now)
    add("campus_ifc", campus, reference=campus_ref, reference_kind="station_reading",
        coverage=_coverage(window.get("validated_minutes"), 1440, "validated_rain_minutes_24h") if window else None)
    metrics=campus.get('metrics',{})
    rows['campus_ifc']['metric_coverage']=[
        {'id':key,'reference_at':clock((metrics.get(key,{}).get('latest') or {}).get('time'),now),
         'fresh':bool(not fixture and (t:=clock((metrics.get(key,{}).get('latest') or {}).get('time'),now))
                      and now-moment(t)<=timedelta(minutes=MAX_AGE_MINUTES)),
         'instrument_quality':quality(metrics.get(key,{}).get('latest'),key) if metrics.get(key,{}).get('latest') and not fixture else 'not_assessed'}
        for key in METRICS]
    return [rows[key] for key in SOURCE_IDS]


def validate_product(data, stamp, *, fixture=False, classification=None):
    now = moment(stamp)
    if (not now or not isinstance(data, dict) or data.get("schema_version") != 1
            or data.get("kind") != KIND or data.get("generated_at") != stamp
            or data.get("fixture_mode") is not fixture or data.get("retention_days") != KEEP_DAYS
            or data.get("history_status") not in ("initialized", "continued", "previous_unavailable", "fixture")
            or not isinstance(data.get("sources"), list)
            or [r.get("id") for r in data["sources"]] != list(SOURCE_IDS)):
        raise ValueError("Invalid system health identity")
    for row in data["sources"]:
        if (row.get("status") not in STATUSES
                or (row["status"] == "fixture_mode") != fixture
                or type(row.get("consecutive_failed_publications")) is not int
                or row["consecutive_failed_publications"] < 0):
            raise ValueError("Invalid system health source status")
        for key in ("evaluated_at", "reported_attempt_at", "last_successful_check_at", "reference_at"):
            if row.get(key) is not None and not clock(row[key], now):
                raise ValueError("Invalid system health source clock")
        if (row.get("attempt_state") is not None and row["attempt_state"] not in ATTEMPT_STATES
                or row.get("last_download_outcome") is not None and row["last_download_outcome"] not in DOWNLOAD_OUTCOMES
                or row.get("next_attempt_at") is not None and (not moment(row["next_attempt_at"]) or moment(row["next_attempt_at"]) <= now)):
            raise ValueError("Invalid system health attempt metadata")
        if fixture and (row.get("last_successful_check_at") or row.get("reported_attempt_at") or row.get("attempt_state") or row.get("next_attempt_at") or row.get("last_download_outcome")):
            raise ValueError("Synthetic source cannot establish operational success")
        ref = row.get("reference_at")
        age = row.get("reference_age_minutes")
        if (not ref and age is not None) or (ref and age != round((now - moment(ref)).total_seconds()/60, 1)):
            raise ValueError("Invalid system health reference age")
        metrics=row.get('metric_coverage')
        if metrics is not None:
            if (row['id']!='campus_ifc' or not isinstance(metrics,list) or [m.get('id') for m in metrics]!=list(METRICS)
                    or any(m.get('instrument_quality') not in ('confirmed','unknown','not_assessed')
                           or type(m.get('fresh')) is not bool
                           or m.get('reference_at') is not None and not clock(m['reference_at'],now)
                           or m['fresh']!=bool(not fixture and m.get('reference_at') and now-moment(m['reference_at'])<=timedelta(minutes=MAX_AGE_MINUTES))
                           for m in metrics)):
                raise ValueError('Invalid IFC metric coverage')
        c = row.get("coverage")
        if c is not None and (not isinstance(c, dict) or type(c.get("available")) is not int
                              or type(c.get("expected")) is not int
                              or not 0 <= c["available"] <= c["expected"]):
            raise ValueError("Invalid system health coverage")
    daily = data.get("daily")
    if not isinstance(daily, list) or len(daily) > KEEP_DAYS or (fixture and daily):
        raise ValueError("Invalid system health retention")
    days = [r.get("date") for r in daily]
    today = now.astimezone(TZ).date()
    allowed = {(today-timedelta(days=i)).isoformat() for i in range(KEEP_DAYS)}
    if any(d not in allowed for d in days) or days != sorted(set(days)):
        raise ValueError("Invalid system health day")
    for day in daily:
        count = day.get("publications")
        sources = day.get("sources")
        if type(count) is not int or count < 1 or not isinstance(sources, dict) or set(sources) != set(SOURCE_IDS):
            raise ValueError("Invalid system health daily sample count")
        for counts in sources.values():
            if (not isinstance(counts, dict) or set(counts)-STATUSES
                    or any(type(n) is not int or n < 1 for n in counts.values())
                    or sum(counts.values()) != count or "fixture_mode" in counts):
                raise ValueError("Invalid system health daily counts")
    # Legacy products before A08 lack cadence; the new producer always includes it.
    if 'publication_cadence' in data:
        validate_cadence(data['publication_cadence'],stamp,fixture=fixture)
    if classification is not None and data.get("risk") != risk_summary(classification, stamp):
        raise ValueError("System health risk differs from published classification")


def summarize(manifest, details, feeds, comparison, campus, classification, stamp,
              *, previous=None, previous_unavailable=False, fixture=False):
    now = moment(stamp)
    rows = collect_rows(manifest, details, feeds, comparison, campus, stamp, fixture=fixture)
    daily = []
    state = "fixture" if fixture else "previous_unavailable" if previous_unavailable else "initialized"
    old = {}
    prior_at = None
    if previous is not None and not fixture:
        try:
            old_stamp = previous["generated_at"]
            validate_product(previous, old_stamp)
            prior_at = moment(old_stamp)
            if not prior_at or prior_at > now:
                raise ValueError("Future diagnostic publication")
            old = {r["id"]: r for r in previous["sources"]}
            cutoff = (now.astimezone(TZ).date()-timedelta(days=KEEP_DAYS-1)).isoformat()
            from copy import deepcopy
            daily = [deepcopy(r) for r in previous["daily"] if r["date"] >= cutoff]
            state = "continued"
        except (ValueError, TypeError, KeyError, AttributeError):
            state = "previous_unavailable"
            daily, old, prior_at = [], {}, None
    same = prior_at == now
    for row in rows:
        prior = old.get(row["id"], {})
        row["last_successful_check_at"] = latest((row["last_successful_check_at"], prior.get("last_successful_check_at")), now)
        if row["status"] in FAILURES:
            row["consecutive_failed_publications"] = nonnegative(prior.get("consecutive_failed_publications")) + (0 if same and prior.get("status") in FAILURES else 1)
    if not fixture:
        day = now.astimezone(TZ).date().isoformat()
        if not daily or daily[-1]["date"] != day:
            daily.append({"date": day, "publications": 0, "sources": {key: {} for key in SOURCE_IDS}})
        current = daily[-1]
        if not same:
            current["publications"] += 1
        for row in rows:
            counts = current["sources"][row["id"]]
            if same:
                old_status = old[row["id"]]["status"]
                counts[old_status] -= 1
                if not counts[old_status]:
                    del counts[old_status]
            counts[row["status"]] = counts.get(row["status"], 0)+1
    product = {
        "schema_version": 1, "kind": KIND, "generated_at": stamp,
        "fixture_mode": fixture, "retention_days": KEEP_DAYS, "history_status": state,
        "sources": rows, "daily": daily, "risk": risk_summary(classification, stamp),
        "publication_cadence": summarize_cadence(stamp,previous=previous if state=="continued" else None,
                                      previous_unavailable=state=="previous_unavailable",fixture=fixture),
        "note": "Counts are published samples, not HTTP requests or continuous availability. Missing reference means no proven source clock; cached data do not renew success.",
    }
    validate_product(product, stamp, fixture=fixture, classification=classification)
    return product
