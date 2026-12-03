"""Local evidence synthesis; equal station relevance, no institutional decision."""
from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from statistics import mean, median
from zoneinfo import ZoneInfo

from .analysis import fresh, forecast_analysis, hourly_bins, iso, local, moment, valid_number
from .objective_analysis import band
from .instrument_quality import quality, statistical_eligible, THERMO_VARIABLES
from .campus_history import merge as merge_campus_history, contextual as campus_context, recent_wind_peaks, validate_history as validate_campus_history

VERSION = 'araquari-multisource-v1'
KIND = 'araquari_multisource_weather_not_institutional_level'
HISTORY_KIND = 'araquari_normalized_evidence_history'
STATIONS = {'420130701A': 'Rainha', '420130702A': 'Porto Grande',
            '420130704A': 'Centro', 'ifc-araquari': 'IFC Araquari'}
CAMPUS_FIELDS = {'temperature': ('temperature_c', '°C', -50, 65),
                 'humidity': ('humidity_pct', '%', 0, 100),
                 'pressure': ('pressure_hpa', 'hPa', 800, 1100),
                 'wind_avg': ('wind_kmh', 'km/h', 0, 400),
                 'wind_gust': ('gust_kmh', 'km/h', 0, 400),
                 'rain_daily': ('rain_daily_mm', 'mm', 0, 2000),
                 'rain_intensity': ('rain_intensity_mmh', 'mm/h', 0, 2000)}
LIFETIME = {'rain_1h_mm': 1, 'rain_24h_mm': 6}
MAX_HISTORY = 6000
# Fine legacy daily-counter bins support only the current rolling 1/24 h
# fallback. 26 h covers 24 h + 1.5 h maximum endpoint age + bin margin.
COUNTER_HISTORY_HOURS = 26
MAX_FULL_ASSESSMENTS = 48
FULL_ASSESSMENT_HOURS = 24
TZ = ZoneInfo('America/Sao_Paulo')


def evidence(source, station, variable, value, end, *, hours=0, unit='', ttl=1.5, method='reported', **extra):
    t = moment(end)
    return {'source': source, 'station': station, 'name': STATIONS.get(station, station),
            'nature': 'observation', 'variable': variable, 'value': value, 'unit': unit,
            'start_at': iso(t-timedelta(hours=hours)), 'end_at': iso(t),
            'valid_until': iso(t+timedelta(hours=ttl)), 'method': method,
            'weight': 1, 'scope': 'araquari', **extra}


def local_observations(primary, campus, sensors, stamp):
    now = moment(stamp)
    rows, rejected = [], []
    rain = primary.get('observed_rain', {})
    if rain.get('status') == 'available':
        for s in rain.get('stations', []):
            if s.get('code') not in STATIONS: continue
            for hours in (1, 24):
                key = f'rain_{hours}h_mm'
                if valid_number(s.get(key), 0, 500 if hours == 1 else 1500) and fresh(s.get('observed_at'), now, LIFETIME[key]):
                    rows.append(evidence('cemaden', s['code'], key, s[key], s['observed_at'], hours=hours, unit='mm', ttl=LIFETIME[key]))
    if sensors.get('status') == 'available' and fresh(sensors.get('checked_at'), now, 6):
        for s in sensors.get('stations', []):
            if s.get('code') not in STATIONS: continue
            for r in s.get('readings', []):
                if r.get('sensor_id') == 60 and r.get('unit') == '°C' and valid_number(r.get('value'), -50, 65) and fresh(r.get('observed_at'), now, 1.5):
                    rows.append(evidence('cemaden', s['code'], 'temperature_c', r['value'], r['observed_at'], unit='°C'))
    if campus.get('status') == 'available' and fresh(campus.get('checked_at'), now, 1.5):
        metrics = campus.get('metrics', {})
        temp, humidity = (metrics.get(k, {}).get('latest') or {} for k in ('temperature', 'humidity'))
        # A simultaneous zero temperature/humidity is a known sensor failure
        # signature, not evidence of freezing weather or a reason to erase wind.
        suspect = (temp.get('value') == 0 and humidity.get('value') == 0 and temp.get('time') == humidity.get('time'))
        for key, (variable, unit, low, high) in CAMPUS_FIELDS.items():
            r = metrics.get(key, {}).get('latest') or {}
            reason = 'simultaneous_temperature_humidity_zero' if suspect and key in ('temperature', 'humidity') else None
            if not valid_number(r.get('value'), low, high) or not fresh(r.get('time'), now, 1.5):
                reason = reason or 'missing_invalid_or_stale'
            if reason:
                rejected.append({'station': 'ifc-araquari', 'variable': variable, 'reason': reason})
                continue
            q=quality(r,key)
            if q=='rejected':
                rejected.append({'station':'ifc-araquari','variable':variable,'reason':'instrument_quality_rejected'})
                continue
            rows.append(evidence('ifc', 'ifc-araquari', variable, r['value'], r['time'], unit=unit,
                                 method='reported_interval_unverified' if key.startswith('wind') else 'reported',
                                 instrument_quality=q))
    return rows, rejected


def _fine_daily_counter(row):
    return (row.get('source') == 'ifc' and row.get('station') == 'ifc-araquari'
            and row.get('variable') == 'rain_daily_mm' and row.get('method') == 'five_minute_counter_max')


def retention_summary(records):
    counters = [r for r in records if _fine_daily_counter(r)]
    def span(rows):
        times = [moment(r.get('end_at')) for r in rows]
        if any(t is None for t in times):
            raise ValueError('Invalid retention clock')
        return {'records': len(rows), 'first_at': iso(min(times)) if times else None,
                'last_at': iso(max(times)) if times else None}
    return {'version': 1, 'maximum_records': MAX_HISTORY, 'other_retention_days': 7,
            'fine_daily_counter_retention_hours': COUNTER_HISTORY_HOURS,
            'at_capacity': len(records) == MAX_HISTORY,
            'all': span(records), 'fine_daily_counter': span(counters),
            'other': span([r for r in records if not _fine_daily_counter(r)])}


def validate_history_retention(history, stamp):
    records = history.get('records')
    now = moment(stamp)
    if (not now or history.get('retention_days') != 7 or not isinstance(records, list)
            or len(records) > MAX_HISTORY or any(not isinstance(r, dict) for r in records)):
        raise ValueError('Invalid multisource retention')
    for row in records:
        t = moment(row.get('end_at'))
        cutoff = now - (timedelta(hours=COUNTER_HISTORY_HOURS) if _fine_daily_counter(row) else timedelta(days=7))
        if not t or not cutoff <= t <= now:
            raise ValueError('Multisource record exceeds its retention window')
    if history.get('retention') != retention_summary(records):
        raise ValueError('Invalid multisource retention summary')


def merge_history(previous, observations, campus, stamp):
    now = moment(stamp)
    if previous is not None and (previous.get('kind') != HISTORY_KIND or previous.get('schema_version') != 1
                                or not isinstance(previous.get('records'), list) or len(previous['records']) > MAX_HISTORY):
        raise ValueError('Invalid multisource history; refusing history loss')
    candidates = list((previous or {}).get('records', [])) + observations
    # Counter history is necessary to derive rolling windows, never sum counters.
    if campus.get('status') in ('available', 'stale'):
        for p in campus.get('metrics', {}).get('rain_daily', {}).get('series', []):
            if moment(p.get('time')) and valid_number(p.get('value'), 0, 2000):
                candidates.append(evidence('ifc', 'ifc-araquari', 'rain_daily_mm', p['value'], p['time'], unit='mm', method='five_minute_counter_max'))
    unique, conflicts = {}, set()
    for r in candidates:
        t = moment(r.get('end_at')) if isinstance(r, dict) else None
        if (not t or not now-timedelta(days=7) <= t <= now or r.get('station') not in STATIONS
                or r.get('nature') != 'observation' or not valid_number(r.get('value'))): continue
        # Counter samples represent five-minute intervals, not instants.
        # A conflicting value in the same bin invalidates that bin.
        if (r['station'] == 'ifc-araquari' and r['variable'] == 'rain_daily_mm'
                and r['method'] == 'five_minute_counter_max'):
            t = t.replace(minute=(t.minute // 5) * 5, second=0, microsecond=0)
            r = {**r, 'start_at': iso(t), 'end_at': iso(t),
                 'valid_until': iso(t+timedelta(hours=1.5))}
        # Prune only operational counter bins, after normalizing the clock.
        # Keep the independent seven-day conflict ledger for instrumental
        # history vetoes, even when a counter sample itself has expired.
        if _fine_daily_counter(r) and t < now-timedelta(hours=COUNTER_HISTORY_HOURS):
            continue
        if r.get('source')=='ifc' and r['variable'] in THERMO_VARIABLES:
            r={**r,'instrument_quality':quality(r,r['variable'])}
            if r['instrument_quality']=='rejected':
                conflicts.add((r['station'],r['variable'],r['end_at'],r['method']))
                continue
        key = (r['station'], r['variable'], r['end_at'], r['method'])
        if key in unique and unique[key]['value'] != r['value']: conflicts.add(key)
        unique[key] = r
    for r in (previous or {}).get('conflicts', []):
        t = moment(r.get('end_at'))
        if t and t >= now-timedelta(days=7):
            if (r.get('station') == 'ifc-araquari' and r.get('variable') == 'rain_daily_mm'
                    and r.get('method') == 'five_minute_counter_max'):
                t = t.replace(minute=(t.minute // 5) * 5, second=0, microsecond=0)
            conflicts.add((r['station'], r['variable'], iso(t), r['method']))
    records = sorted((r for k, r in unique.items() if k not in conflicts), key=lambda r: (r['end_at'], r['station'], r['variable']))[-MAX_HISTORY:]
    assessments = (previous or {}).get('assessments', [])
    if not isinstance(assessments, list) or len(assessments) > 336:
        raise ValueError('Invalid multisource assessment history')
    assessments = [r for r in assessments if isinstance(r, dict) and moment(r.get('generated_at'))
                   and now-timedelta(hours=FULL_ASSESSMENT_HOURS) <= moment(r['generated_at']) <= now]
    assessments = assessments[-MAX_FULL_ASSESSMENTS:]
    return {'schema_version': 1, 'kind': HISTORY_KIND, 'generated_at': stamp, 'retention_days': 7,
            'method_version': VERSION, 'records': records, 'assessments': assessments,
            'retention': retention_summary(records),
            'conflicts': [dict(zip(('station', 'variable', 'end_at', 'method'), k)) for k in sorted(conflicts)[-MAX_HISTORY:]]}


def counter_window(records, hours, stamp):
    """Counter differences only over continuous, monotonic, same-day samples.

    Do not reconstruct rain across an unverified reset; gaps >12 min invalidate
    the window. A rolling 24h window may consequently remain unavailable.
    """
    now = moment(stamp)
    points = {moment(r['end_at']): r['value'] for r in records
              if r['station'] == 'ifc-araquari' and r['variable'] == 'rain_daily_mm' and r['method'] == 'five_minute_counter_max'}
    if not points: return None
    end = max(points)
    start = end-timedelta(hours=hours)
    if not fresh(iso(end), now, 1 if hours == 1 else 1.5) or start not in points: return None
    selected = sorted(t for t in points if start <= t <= end)
    if len(selected) != hours*12+1 or any((b-a).total_seconds() != 300 or points[b] < points[a] for a, b in zip(selected, selected[1:])): return None
    if start.astimezone(TZ).date() != end.astimezone(TZ).date(): return None
    # MAX buckets provide an interval approximation, explicitly excluded from
    # institutional threshold matching until the source reset/interval is known.
    return evidence('ifc', 'ifc-araquari', f'rain_{hours}h_mm', round(points[end]-points[start], 3), iso(end),
                    hours=hours, unit='mm', ttl=LIFETIME[f'rain_{hours}h_mm'], method='counter_difference_5min_approximation',
                    interval_uncertainty_minutes=5, threshold_eligible=False)


# Explicit descriptive comparison tolerances, not validated meteorological
# equivalence or thresholds for institutional action. Rain windows must have
# their declared duration; daily counters and instantaneous values stay apart.
STAT_RULES = {
    'rain_1h_mm': ('mm', 1, 10, 0, 500),
    'rain_24h_mm': ('mm', 24, 30, 0, 1500),
    'rain_daily_mm': ('mm', 0, 10, 0, 2000),
    'rain_intensity_mmh': ('mm/h', 0, 10, 0, 2000),
    'wind_kmh': ('km/h', 0, 10, 0, 400),
    'gust_kmh': ('km/h', 0, 10, 0, 450),
    'temperature_c': ('°C', 0, 15, -50, 65),
    'humidity_pct': ('%', 0, 15, 0, 100),
    'pressure_hpa': ('hPa', 0, 15, 800, 1100),
}


def statistics(rows, variable, stamp):
    """One newest compatible measurement per local station, equal weights.

    Preserve individual evidence outside the descriptive cohort. Proximity
    in time does not establish equal exposure, calibration or spatial coverage.
    """
    now = moment(stamp)
    unit, hours, minutes, lo, hi = STAT_RULES[variable]
    rejected = {}
    def reject(reason):
        rejected[reason] = rejected.get(reason, 0) + 1

    grouped = {}
    for r in rows:
        if not isinstance(r, dict) or r.get('variable') != variable:
            continue
        a, b, expiry = (moment(r.get(k)) for k in ('start_at', 'end_at', 'valid_until'))
        if r.get('station') not in STATIONS or r.get('scope') != 'araquari' or r.get('nature') != 'observation':
            reject('not_local_registered_observation'); continue
        if not statistical_eligible(r):
            reject('instrument_quality_not_confirmed'); continue
        if r.get('unit') != unit or not valid_number(r.get('value'), lo, hi) or r.get('weight') != 1:
            reject('invalid_unit_value_or_weight'); continue
        if not a or not b or not expiry or not a <= b <= now < expiry:
            reject('invalid_future_or_expired_time'); continue
        if b-a != timedelta(hours=hours):
            reject('incompatible_nominal_interval'); continue
        grouped.setdefault(r['station'], []).append((b, r))

    unique = []
    for station, items in sorted(grouped.items()):
        newest = max(b for b, _ in items)
        candidates = [r for b, r in items if b == newest]
        signatures = {(r['value'], r.get('method'), r.get('interval_uncertainty_minutes'),
                       r.get('aggregation')) for r in candidates}
        if len(signatures) != 1:
            reject('conflicting_latest_station_readings'); continue
        unique.append((newest, candidates[0]))

    latest = max((b for b, _ in unique), default=None)
    members = [r for b, r in unique if latest-b <= timedelta(minutes=minutes)] if latest else []
    span = (latest-min(moment(r['end_at']) for r in members)).total_seconds()/60 if members else None
    excluded = len(unique)-len(members)
    result = {'variable': variable, 'status': 'unavailable', 'members': [], 'station_count': 0,
              'comparison': {'policy': 'local_station_cohort_v2', 'nominal_hours': hours,
                             'maximum_endpoint_difference_minutes': minutes,
                             'actual_endpoint_difference_minutes': span,
                             'reference_end_at': iso(latest) if latest else None,
                             'eligible_station_count_before_time_filter': len(unique),
                             'exclusions': rejected,
                             'spatial_scope': 'station_points_not_municipal_mean',
                             'representativeness': 'not_established',
                             'interval_methods': sorted({r.get('method') or 'unknown' for r in members}),
                             'interval_uncertainty_minutes': max((r.get('interval_uncertainty_minutes') or 0 for r in members), default=0),
                             'instrumental_equivalence': 'not_established'},
              'excluded_time_count': excluded,
              'period_note': f'Same nominal interval; station endpoints within {minutes} min. Instrumental and spatial equivalence not established.'}
    if members:
        values = [r['value'] for r in members]
        result.update(status='available', station_count=len(members), unit=unit,
                      mean=round(mean(values), 3), median=round(median(values), 3),
                      minimum=min(values), maximum=max(values), members=members,
                      weighting='equal_per_station')
    return result


def select_forecast(comparison, stamp, archive=None):
    """Select a complete product per variable; never splice hourly sources."""
    now = moment(stamp); start = now.replace(minute=0, second=0, microsecond=0)
    selections, combined = {}, {}
    records = list(comparison.get('records', []))
    # Current complete products take precedence. Recovery uses a whole original
    # run, newest publication first; failures remain visible in comparison.
    if archive:
        from .forecast_comparison import ARCHIVE_KIND
        if (archive.get('kind') != ARCHIVE_KIND or archive.get('schema_version') != 1
                or archive.get('location_id') != 'araquari'):
            raise ValueError('Invalid recovery archive')
        publications = [p for p in archive.get('publications', [])
                        if moment(p.get('saved_at')) and now-timedelta(hours=8) < moment(p['saved_at']) <= now]
        for publication in sorted(publications, key=lambda p: p['saved_at'], reverse=True):
            for record in publication.get('records', []):
                if record.get('location_id', 'araquari') != 'araquari': continue
                collected = moment(record.get('collected_at'))
                if not collected or collected > moment(publication['saved_at']): continue
                records.append({**record, 'retained_previous': True, 'archive_saved_at': publication['saved_at']})
    for field in ('precipitation_mm', 'wind_kmh', 'gust_kmh', 'temperature_c'):
        slots = [start+timedelta(hours=i) for i in (range(1, 25) if field == 'precipitation_mm' else range(24))]
        candidates = []
        for record in records:
            if record.get('status') != 'available' or not fresh(record.get('collected_at'), now, 8): continue
            if record.get('reference_at') and not fresh(record['reference_at'], now, 8): continue
            expiry = min(moment(record['collected_at']), moment(record.get('reference_at')) or moment(record['collected_at']))+timedelta(hours=8)
            if now >= expiry: continue
            bins = hourly_bins(record.get('hourly', []), field)
            if not all(t in bins for t in slots): continue
            candidates.append((record, bins))
        if not candidates:
            selections[field] = {'status': 'unavailable', 'reason': 'no_complete_24h_product'}
            continue
        record, bins = candidates[0]
        selections[field] = {'status': 'available', 'id': record['id'], 'name': record['name'],
            'provider': record.get('provider', 'Open-Meteo'), 'collected_at': record['collected_at'],
            'valid_until': iso(min(moment(record['collected_at']), moment(record.get('reference_at')) or moment(record['collected_at']))+timedelta(hours=8)),
            'reference_at': record.get('reference_at'),
            'retained_previous': record.get('retained_previous', False),
            'archive_saved_at': record.get('archive_saved_at'),
            'fallback': record['id'] != 'best_match', 'reason': 'first_fresh_complete_product_not_skill_ranking',
            'requested_point': record.get('requested_point'), 'grid_point': record.get('grid_point')}
        for t, value in bins.items():
            combined.setdefault(t, {'time': iso(t)})[field] = value
    available = [s for s in selections.values() if s['status'] == 'available']
    detail = {'collected_at': min((s['collected_at'] for s in available), default=None),
              'current': {'time': min((s['collected_at'] for s in available), default=None)},
              'hourly': [r for _, r in sorted(combined.items())]}
    result = forecast_analysis(detail, now) if available else forecast_analysis({}, now)
    result['sources_by_variable'] = selections
    if any(selections['precipitation_mm'].get(k) != selections['gust_kmh'].get(k) for k in ('id', 'collected_at', 'reference_at')):
        result['rain_wind_overlap'] = None
    return result, detail


def forecast_context(comparison, inmet, bulletins, stamp):
    now = moment(stamp); today = now.astimezone(TZ).date().isoformat()
    days = []
    if inmet.get('status') in ('available', 'cached') and fresh(inmet.get('retrieved_at'), now, 6) and moment(inmet.get('valid_until')) and now < moment(inmet['valid_until']):
        for day in inmet.get('days', []):
            if today <= day['day']:
                days.append({'source': 'INMET', 'location_id': 'araquari', 'day': day['day'], 'minimum_c': day.get('minimum_c'), 'maximum_c': day.get('maximum_c'),
                             'periods': day.get('periods', []), 'valid_until': inmet['valid_until'], 'collected_at': inmet['retrieved_at'],
                             'cached': inmet['status'] == 'cached', 'role': 'daily_and_period_synthesis'})
    cptec = comparison.get('cptec', {})
    if cptec.get('status') == 'available' and fresh(cptec.get('checked_at'), now, 6):
        for day in cptec.get('days', []):
            if day.get('day', '') >= today:
                days.append({'source': 'CPTEC/INPE', **day, 'locality': cptec.get('locality'),
                             'role': 'daily_context_boundaries_not_conciliated', 'collected_at': cptec['checked_at'],
                             'valid_until': iso(moment(cptec['checked_at'])+timedelta(hours=6))})
    editorial = []
    if bulletins.get('status') in ('available', 'cached') and fresh(bulletins.get('retrieved_at'), now, 6):
        editorial = [{'source': 'Epagri/Ciram', 'title': b.get('title'), 'url': b.get('url'),
                      'valid_until': iso(moment(bulletins['retrieved_at'])+timedelta(hours=6))} for b in bulletins.get('bulletins', [])[:4]]
    return {'days': days, 'editorial': editorial, 'comparison': inmet.get('daily_comparison', []),
            'shared_dependencies': ['best_match, ECMWF and GFS use Open-Meteo and may share model ancestry'],
            'hourly_product_priority': ['best_match', 'ecmwf_ifs025', 'ncep_gfs_global'],
            'priority_basis': 'operational_coverage_not_validated_local_skill',
            'other_sources': [{'source': 'OpenWeather', 'status': 'not_configured', 'reason': 'no_active_adapter_or_credentials_in_current_application'}]}


def notices(dashboard, stamp):
    now = moment(stamp); rows = []
    for n in dashboard.get('assessment', {}).get('base_assessment', {}).get('evidence', []):
        if n.get('status') != 'eligible' or not moment(n.get('valid_until')) or now >= moment(n['valid_until']): continue
        # The issued notice remains valid until its official end, independently of retrieval age.
        rows.append({'source': 'Epagri/Ciram', 'id': n.get('url'), 'title': n.get('title'), 'url': n.get('url'),
                     'scope': n.get('scope'), 'start_at': n.get('valid_from'), 'end_at': n['valid_until'],
                     'valid_until': n['valid_until'],
                     'assessment_text': n.get('summary') or n.get('title') or '',
                     'retained_previous': n.get('retained_previous', False),
                     'severity': 'Consultar texto original', 'normative_correspondence': n.get('supports_level'), 'weight': 1})
    feed = dashboard.get('inmet_context', {})
    if feed.get('status') in ('available', 'stale') or feed.get('retained_previous'):
        for n in feed.get('notices', []):
            # Unverified windows remain accessible in details, not promoted to active evidence.
            start, end = moment(n.get('start_at')), moment(n.get('end_at'))
            if not start or not end or not start < end or end <= now or start > now+timedelta(days=14): continue
            if not any(m.get('location_id') == 'araquari' for m in n.get('municipalities', [])): continue
            rows.append({'source': 'INMET', 'id': n.get('id'), 'title': n.get('type'), 'url': n.get('url'),
                         'scope': 'municipality_explicit', 'start_at': n['start_at'], 'end_at': n['end_at'],
                         'valid_until': n['end_at'],
                         'severity': n.get('severity'), 'assessment_text': str(n.get('type') or '')+'. '+'. '.join(n.get('risks') or []), 'retained_previous': n.get('retained_previous', False), 'weight': 1})
    return sorted(rows, key=lambda n: (n['start_at'], n['source'], n['id'] or ''))


def build(dashboard, primary, campus, sensors, comparison, inmet, bulletins, stamp, previous=None, forecast_archive=None, supplemental=None):
    from .campus_rain import merge_rain, preserve_quality
    quality_memory=preserve_quality(campus,(previous or {}).get('campus_quality_memory'),stamp) if 'quality' in campus or (previous or {}).get('campus_quality_memory') else {}
    observations, rejected = local_observations(primary, campus, sensors, stamp)
    observations = [r for r in observations if moment(r["end_at"]) <= moment(stamp)]
    # Rejection memory vetoes old normalized readings in the affected bin;
    # raw chart history remains available only where no negative flag exists.
    previous_for_merge=previous
    if previous and quality_memory:
        blocked={CAMPUS_FIELDS[k][0]:{moment(t) for t in times} for k,times in quality_memory.items() if k in CAMPUS_FIELDS}
        def allowed(row):
            t=moment(row.get('end_at'))
            return not (row.get('source')=='ifc' and t and t.replace(minute=t.minute//5*5,second=0,microsecond=0) in blocked.get(row.get('variable'),set()))
        previous_for_merge={**previous,'records':[r for r in previous.get('records',[]) if allowed(r)]}
    history = merge_history(previous_for_merge, observations, campus, stamp)
    counter_conflicts = {moment(r["end_at"]) for r in history["conflicts"]
                         if r["station"] == "ifc-araquari" and r["variable"] == "rain_daily_mm"
                         and r["method"] == "five_minute_counter_max"}
    instrumental = merge_campus_history((previous or {}).get('campus_history'), campus, stamp, counter_conflicts,
                                        quality_blocked=quality_memory)
    reconstructed_raw = campus.get('rain_reconstruction', {})
    reconstructed, rain_archive = merge_rain((previous or {}).get('campus_rain_archive'), reconstructed_raw, stamp) if reconstructed_raw or (previous or {}).get('campus_rain_archive') else ({},{})
    from .campus_rain import METHOD as TOTAL_METHOD, validate_rain
    if reconstructed:
        validate_rain(reconstructed, stamp)
    complete = {r['hours']:r for r in reconstructed.get('windows', []) if r.get('validated_complete')}
    contextual_complete = {r['hours']:r for r in reconstructed.get('windows', []) if r['complete']}
    for hours in (1, 24):
        r = complete.get(hours)
        if r and fresh(r['end_at'], moment(stamp), 1 if hours == 1 else 1.5):
            derived = evidence('ifc','ifc-araquari',f'rain_{hours}h_mm',r['value'],r['end_at'],
                               hours=hours,unit='mm',ttl=LIFETIME[f'rain_{hours}h_mm'],method=TOTAL_METHOD,
                               interval_uncertainty_minutes=5,threshold_eligible=False)
        elif not reconstructed.get('authoritative_from') and reconstructed_raw.get('status') not in ('available','no_valid_intervals'):
            derived = counter_window(history['records'], hours, stamp)
        else:
            derived = None
        if derived: observations.append(derived)
    history = merge_history(history, observations, campus, stamp)
    history['campus_history'] = instrumental
    history['campus_rain_archive'] = rain_archive
    history['campus_quality_memory'] = quality_memory
    context_campus = campus_context(campus, stamp, counter_conflicts)
    context_campus['quality'] = campus.get('quality', {})
    if reconstructed:
        context_campus['rain_reconstruction'] = reconstructed
        if reconstructed.get('windows'):
            fallback = {r['hours']:r for r in context_campus['rain_windows']}
            for r in reconstructed['windows']:
                if reconstructed.get('authoritative_from') or r['complete'] or not fallback.get(r['hours'], {}).get('complete'):
                    fallback[r['hours']] = r
            context_campus['rain_windows'] = [fallback[h] for h in sorted(fallback)]
    variables = ('rain_1h_mm', 'rain_24h_mm', 'rain_daily_mm', 'rain_intensity_mmh', 'wind_kmh', 'gust_kmh', 'temperature_c', 'humidity_pct', 'pressure_hpa')
    stats = {k: statistics(observations, k, stamp) for k in variables}
    forecast, detail = select_forecast(comparison, stamp, forecast_archive)
    advisory = notices(dashboard, stamp)
    signals = []
    for r in observations:
        b = band(r['value'], r['variable']) if r['variable'] in ('rain_1h_mm', 'rain_24h_mm', 'wind_kmh', 'gust_kmh') else None
        if b is not None and r.get('threshold_eligible', True): signals.append({**r, 'band': b})
    # Peaks in the available five-minute series are independent evidence,
    # not extra stations or fabricated instantaneous readings.
    for key, peak in recent_wind_peaks(campus, stamp):
        variable = CAMPUS_FIELDS[key][0]
        b = band(peak['value'], variable)
        if not b:
            continue
        if any(r['station'] == 'ifc-araquari' and r['variable'] == variable and
               r['value'] >= peak['value'] and moment(r['end_at']) >= moment(peak['time']) for r in signals):
            continue
        r = evidence('ifc', 'ifc-araquari', variable, peak['value'], peak['time'], unit='km/h',
                     method='reported_interval_unverified', ttl=1, interval_uncertainty_minutes=5,
                     support='five_minute_peak', aggregation='MAX' if key == 'wind_gust' else 'AVG')
        signals.append({**r, 'band': b})
    regional = []
    for r in primary.get('recent_observations', []):
        if r.get('source') != 'NOAA/METAR' or not valid_number(r.get('distance_km'), 0, 25) or not fresh(r.get('observed_at'), moment(stamp), 2) or moment(r['observed_at'])>moment(stamp): continue
        for variable in ('wind_kmh', 'gust_kmh', 'temperature_c'):
            value = r.get(variable)
            if not valid_number(value, -80 if variable == 'temperature_c' else 0, 65 if variable == 'temperature_c' else 450): continue
            row = evidence('NOAA/METAR', r['code'], variable, value, r['observed_at'], unit='°C' if variable == 'temperature_c' else 'km/h', ttl=2,
                           name=r.get('name') or r['code'], scope='regional_not_araquari_station', distance_km=r['distance_km'])
            regional.append(row)
            if variable != 'temperature_c': signals.append({**row, 'band': band(value, variable)})
    # Retain valid forecast evidence from each selected variable, no vote counting.
    for field, variable in (('precipitation_mm', 'rain_1h_mm'), ('wind_kmh', 'wind_kmh'), ('gust_kmh', 'gust_kmh')):
        source = forecast.get('sources_by_variable', {}).get(field, {})
        if source.get('status') != 'available': continue
        bins = hourly_bins(detail['hourly'], field); start = moment(forecast['start_at'])
        slots = [start+timedelta(hours=i) for i in (range(1, 25) if field == 'precipitation_mm' else range(24))]
        peak = max(slots, key=lambda t: bins[t])
        signals.append({'source': source['name'], 'station': 'araquari', 'name': source['name'], 'nature': 'forecast',
                        'variable': variable, 'value': bins[peak], 'unit': 'mm' if field == 'precipitation_mm' else 'km/h',
                        'start_at': iso(peak-timedelta(hours=1)) if field == 'precipitation_mm' else iso(peak),
                        'end_at': iso(peak), 'valid_until': source['valid_until'], 'band': band(bins[peak], variable)})
    coverage = {}
    for name, observed_fields, forecast_fields in (('rain', ('rain_1h_mm','rain_24h_mm','rain_daily_mm','rain_intensity_mmh'), ('precipitation_mm',)),
           ('wind', ('wind_kmh','gust_kmh'), ('wind_kmh','gust_kmh')), ('temperature', ('temperature_c',), ('temperature_c',))):
        obs = [r for r in observations if r['variable'] in observed_fields]
        pred = [forecast['sources_by_variable'][f] for f in forecast_fields if forecast['sources_by_variable'][f]['status'] == 'available']
        coverage[name] = {'status': 'observed_and_forecast' if obs and pred else 'observations_only' if obs else 'forecast_only' if pred else 'unavailable',
                          'observed_stations': sorted({r['station'] for r in obs}), 'forecast_sources': sorted({s['name'] for s in pred})}
    from .source_evidence import (cptec_days, model_evidence, antecedent_rain, regional_inmet_rain,
                                  publication_evidence, sensor_inventory)
    supplemental = supplemental or {}
    model_matches=[]
    model_signals, model_ranges, daily_models = model_evidence(comparison, forecast_archive, stamp,
        observed_signals=signals, matches=model_matches, selected=forecast)
    # All usable model evidence participates; the selected product only controls
    # the compact indicators/chart. Shared infrastructure never becomes votes.
    existing={(r['source'],r['variable'],r['end_at'],r['value']) for r in signals}
    signals += [r for r in model_signals if (r['source'],r['variable'],r['end_at'],r['value']) not in existing]
    regional_rain = regional_inmet_rain(supplemental.get('inmet_rain',{}),supplemental.get('point',{}),stamp)
    regional += regional_rain
    signals += regional_rain
    extra_days = cptec_days(comparison,stamp)
    context = forecast_context(comparison, inmet, bulletins, stamp)
    context['days'] = [r for r in context['days'] if r['source']!='CPTEC/INPE']+extra_days
    publications, pending = publication_evidence(bulletins,supplemental.get('defesa',{}),stamp)
    daily_numeric = [{'source':r['source'],'day':r['day'],'minimum_c':r.get('minimum_c'),'maximum_c':r.get('maximum_c'),
                      'valid_until':r['valid_until'],'collected_at':r['collected_at'],'kind':'reported_daily_extremes'}
                     for r in context['days'] if valid_number(r.get('minimum_c'),-60,65) and valid_number(r.get('maximum_c'),-60,65)]
    result = {'schema_version': 1, 'kind': KIND, 'method_version': VERSION, 'location_id': 'araquari', 'generated_at': stamp,
              'station_registry': [{'id': k, 'name': v, 'weight': 1} for k, v in STATIONS.items()],
              'observations': observations, 'regional_observations': regional, 'statistics': stats, 'rejected': rejected, 'signals': signals,
              'coverage': coverage, 'notices': advisory, 'forecast_context': context,
              'antecedent_rain':antecedent_rain(primary,stamp,contextual_complete.values()),'forecast_ranges':model_ranges,'observation_model_matches':model_matches,
              'daily_quantitative':daily_numeric+daily_models,'publication_evidence':publications,'pending_publications':pending,
              'sensor_inventory':sensor_inventory(sensors,stamp),
              'selected_forecast': forecast, 'campus_history': instrumental, 'campus_context': context_campus,
              'observation_history': [r for r in history['records']
                   if r['variable'] in ('rain_1h_mm','rain_24h_mm','temperature_c','wind_kmh','gust_kmh')
                   and moment(r['end_at']) >= moment(stamp)-timedelta(days=7)],
              'formal_level': None, 'notice_weighting': 'equal_meteorological_relevance_not_institutional_color_conversion',
              'normative_assessment': deepcopy(dashboard['assessment']), 'institutional_decision_automated': False}
    assessment = {'generated_at': stamp, 'method_version': VERSION, 'coverage': coverage,
                  'selected_forecasts': forecast['sources_by_variable'], 'notices': advisory,
                  'attention_signals': [r for r in signals if r['band'] > 0], 'rejected': rejected,
                  'publication_evidence':[{k:v for k,v in r.items() if k!='summary'} for r in publications],'forecast_ranges':[{k:v for k,v in r.items() if k!='members'} for r in model_ranges],
                  'antecedent_rain':result['antecedent_rain']}
    snapshots = {r['generated_at']: r for r in history['assessments']}
    snapshots[stamp] = assessment
    history['assessments'] = sorted(snapshots.values(), key=lambda r: r['generated_at'])[-MAX_FULL_ASSESSMENTS:]
    return result, history, detail


def validate_product(data):
    if (data.get('kind') != KIND or data.get('method_version') != VERSION or data.get('location_id') != 'araquari'
            or data.get('formal_level') is not None or data.get('institutional_decision_automated') is not False
            or {s['id']:s['weight'] for s in data.get('station_registry', [])} != {k:1 for k in STATIONS}
            or len(data.get('observation_history', [])) > MAX_HISTORY):
        raise ValueError('Invalid multisource synthesis')
    if 'campus_history' in data:
        validate_campus_history(data['campus_history'], data['generated_at'])
    for r in data.get('observations', []):
        if (r['station'] not in STATIONS or r['weight'] != 1 or not valid_number(r.get('value'))
                or not moment(r.get('end_at')) or not moment(r.get('valid_until'))):
            raise ValueError('Invalid local evidence')
    for stat in data.get('statistics', {}).values():
        members = stat.get('members', [])
        if any(not statistical_eligible(r) for r in members): raise ValueError('Unconfirmed IFC thermohygrometric statistics')
        if stat['station_count'] != len({r['station'] for r in members}): raise ValueError('Duplicate stations in statistics')
        if members and abs(stat['mean']-mean(r['value'] for r in members)) > .001: raise ValueError('Unequal station weighting')
