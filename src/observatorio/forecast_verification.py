"""Bounded retrospective point comparisons, never a model ranking or alert."""
from __future__ import annotations

from bisect import bisect_left
from datetime import timedelta
from math import sqrt
from .analysis import hourly_bins, iso, moment, valid_number

KIND = 'araquari_sampled_forecast_observation_verification'
MODELS = ('best_match', 'ecmwf_ifs025', 'ncep_gfs_global')
STATIONS = ('420130701A', '420130702A', '420130704A')
HORIZONS = (24, 48, 72)
FIELDS = {'precipitation_mm': ('rain_1h_mm', 'mm', 0, 500),
          'temperature_c': ('temperature_c', '°C', -50, 65)}
RETENTION_DAYS = 7
MAX_CAPTURES = 450
MAX_BYTES = 350_000
MIN_PAIRS = 10


def _key(row):
    return row['model'], row['horizon_hours'], row['target_at']


def _validate_captures(captures, now):
    if not isinstance(captures, list) or len(captures) > MAX_CAPTURES:
        raise ValueError('Invalid verification capture bound')
    keys = set()
    for row in captures:
        if not isinstance(row, dict):
            raise ValueError('Invalid verification capture')
        target, saved, collected = (moment(row.get(k)) for k in ('target_at', 'saved_at', 'collected_at'))
        h = row.get('horizon_hours')
        if (row.get('model') not in MODELS or type(h) is not int or h not in HORIZONS
                or not target or not saved or not collected or target.hour % 6
                or target.minute or target.second or target.microsecond or collected > saved or saved > now
                or not timedelta(hours=h) <= target-saved <= timedelta(hours=h+2)
                or not timedelta(hours=h) <= target-collected <= timedelta(hours=h+2)
                or target > now+timedelta(hours=74)):
            raise ValueError('Invalid verification capture clock or identity')
        if any(row.get(k) != iso(t) for k,t in (('target_at',target),('saved_at',saved),('collected_at',collected))):
            raise ValueError('Noncanonical verification clock')
        values = row.get('values')
        if (not isinstance(values, dict) or not values or set(values)-FIELDS.keys()
                or any(not valid_number(v, FIELDS[k][2], FIELDS[k][3]) for k,v in values.items())
                or row.get('model_run_at') is not None):
            raise ValueError('Invalid verification values or model clock')
        key = _key(row)
        if key in keys:
            raise ValueError('Duplicate verification capture')
        keys.add(key)


def _eligible_observations(records, conflicts, now):
    """Use only original documented local CEMADEN values; no interpolated rain."""
    index, invalid = {}, set()
    for row in conflicts:
        if isinstance(row, dict) and row.get('station') in STATIONS and moment(row.get('end_at')):
            invalid.add((row['station'], row.get('variable'), iso(moment(row['end_at']))))
    for row in records:
        if not isinstance(row, dict):
            continue
        station, field = row.get('station'), row.get('variable')
        spec = next((v for v in FIELDS.values() if v[0] == field), None)
        a, b = moment(row.get('start_at')), moment(row.get('end_at'))
        if (station not in STATIONS or not spec or row.get('source') != 'cemaden'
                or row.get('scope') != 'araquari' or row.get('nature') != 'observation'
                or row.get('method') != 'reported' or row.get('threshold_eligible') is False
                or row.get('unit') != spec[1] or not valid_number(row.get('value'), spec[2], spec[3])
                or not a or not b or b > now or b-a != timedelta(hours=1 if field == 'rain_1h_mm' else 0)):
            continue
        key = (station, field, iso(b))
        if key in index and index[key] != row['value']:
            invalid.add(key)
        index[key] = row['value']
    return {key: value for key,value in index.items() if key not in invalid}


def _score(captures, records, conflicts, now):
    observations = _eligible_observations(records, conflicts, now)
    temperature_times = {s:sorted((moment(t), v) for (station,f,t),v in observations.items()
                                 if station==s and f=='temperature_c') for s in STATIONS}
    temperature_clocks = {s:[t for t,_ in points] for s,points in temperature_times.items()}
    groups = {}
    for capture in captures:
        target = moment(capture['target_at'])
        for field, forecast in capture['values'].items():
            obs_field, unit, _, _ = FIELDS[field]
            for station in STATIONS:
                key = (capture['model'], capture['horizon_hours'], field, station)
                group = groups.setdefault(key, {'sampled':0, 'pending':0, 'missing_observation':0, 'errors':[]})
                group['sampled'] += 1
                # Delay scoring to allow late observation arrival. Match rain
                # at exactly the hourly endpoint; temperature within 5 min.
                if now < target+timedelta(hours=2):
                    group['pending'] += 1; continue
                if field == 'precipitation_mm':
                    observed = observations.get((station, obs_field, iso(target)))
                else:
                    points=temperature_times[station]
                    i=bisect_left(temperature_clocks[station],target)
                    options=[(abs((t-target).total_seconds()),t,v) for t,v in points[max(i-1,0):i+1]
                             if abs((t-target).total_seconds())<=300]
                    observed=min(options)[2] if options else None
                if observed is None:
                    group['missing_observation'] += 1; continue
                group['errors'].append(forecast-observed)
    metrics = []
    for (model, horizon, field, station), group in sorted(groups.items()):
        errors = group.pop('errors'); n = len(errors)
        report = n >= MIN_PAIRS
        metrics.append({'model':model, 'horizon_hours':horizon, 'variable':field, 'station':station,
                        'unit':FIELDS[field][1], **group, 'matched':n,
                        'status':'descriptive_sample' if report else 'insufficient_pairs',
                        'mae':round(sum(abs(e) for e in errors)/n, 3) if report else None,
                        'bias':round(sum(errors)/n, 3) if report else None,
                        'rmse':round(sqrt(sum(e*e for e in errors)/n), 3) if report else None})
    return metrics


def summarize(comparison, history, stamp, *, previous=None, previous_unavailable=False, fixture=False):
    now = moment(stamp)
    if not now:
        raise ValueError('Invalid verification clock')
    captures = {}
    continuity = stamp
    recovery = 'fixture' if fixture else 'history_unavailable' if previous_unavailable else 'first_publication'
    if previous is not None and not fixture:
        try:
            prior_stamp = moment(previous.get('generated_at'))
            if (not prior_stamp or prior_stamp > now or previous.get('kind') != KIND
                    or previous.get('schema_version') != 1 or previous.get('location_id') != 'araquari'
                    or previous.get('fixture_mode') is not False):
                raise ValueError('Invalid previous verification archive')
            _validate_captures(previous.get('captures'), prior_stamp)
            since = moment(previous.get('continuity_since'))
            if not since or since > prior_stamp:
                raise ValueError('Invalid verification continuity')
            continuity = iso(since)
            captures = {_key(row):row for row in previous['captures']
                        if moment(row['target_at']) >= now-timedelta(days=RETENTION_DAYS)}
            recovery = 'continued'
        except (AttributeError, TypeError, ValueError, KeyError):
            recovery = 'invalid_previous'
    if not fixture:
        for record in comparison.get('records', []):
            collected = moment(record.get('collected_at'))
            if (record.get('id') not in MODELS or record.get('status') != 'available'
                    or record.get('location_id') != 'araquari' or not collected or collected > now
                    or record.get('retained_previous')):
                continue
            bins = {field:hourly_bins(record.get('hourly', []),field) for field in FIELDS}
            for h in HORIZONS:
                earliest = now+timedelta(hours=h)
                for target in sorted(set().union(*(b.keys() for b in bins.values()))):
                    if (target.hour % 6 or target.minute or target.second or target.microsecond
                            or not earliest <= target <= earliest+timedelta(hours=2)
                            or not timedelta(hours=h) <= target-collected <= timedelta(hours=h+2)):
                        continue
                    values = {field:b[target] for field,b in bins.items() if target in b
                              and valid_number(b[target],FIELDS[field][2],FIELDS[field][3])}
                    if values:
                        row = {'model':record['id'], 'horizon_hours':h, 'target_at':iso(target),
                               'saved_at':stamp, 'collected_at':iso(collected), 'model_run_at':None, 'values':values}
                        # First published sample immutable; never replace it with a later forecast.
                        captures.setdefault(_key(row), row)
    rows = sorted(captures.values(),key=lambda r:(r['target_at'],r['model'],r['horizon_hours']))
    _validate_captures(rows,now)
    metrics = _score(rows,history.get('records',[]),history.get('conflicts',[]),now) if not fixture else []
    return {'schema_version':1, 'kind':KIND, 'location_id':'araquari', 'generated_at':stamp,
            'fixture_mode':fixture, 'continuity_since':continuity, 'recovery_status':recovery,
            'retention_days':RETENTION_DAYS, 'horizons_hours':list(HORIZONS), 'min_pairs':MIN_PAIRS,
            'capture_basis':'first_publication_24_48_72h_plus_0_to_2h_before_target_not_model_run',
            'captures':rows, 'metrics':metrics,
            'limitations':['Amostras nos horários UTC 00/06/12/18; antecedência da captura, não da rodada.',
                           'Pares por estação CEMADEN; chuva de 1 h com fim idêntico e temperatura até 5 min.',
                           'IFC e vento/rajada não incluídos nesta primeira verificação: qualidade ou intervalo instrumental ainda não comparáveis.',
                           'Histórico móvel; ausência de par não equivale a zero. Pontos e grades não são espacialmente equivalentes.',
                           'Não é ranking de habilidade, probabilidade, garantia de precisão ou insumo da classificação de risco.']}


def validate_product(data, stamp, *, fixture=False, history=None):
    if (not isinstance(data, dict) or data.get('schema_version') != 1 or data.get('kind') != KIND
            or data.get('location_id') != 'araquari' or data.get('generated_at') != stamp
            or data.get('fixture_mode') is not fixture or data.get('retention_days') != RETENTION_DAYS
            or data.get('horizons_hours') != list(HORIZONS) or data.get('min_pairs') != MIN_PAIRS
            or data.get('recovery_status') not in ('fixture','first_publication','history_unavailable','invalid_previous','continued')):
        raise ValueError('Invalid forecast verification contract')
    now = moment(stamp)
    since = moment(data.get('continuity_since'))
    if not since or since > now:
        raise ValueError('Invalid forecast verification continuity')
    _validate_captures(data.get('captures'),now)
    if any(moment(r['target_at']) < now-timedelta(days=RETENTION_DAYS) for r in data['captures']):
        raise ValueError('Expired verification capture')
    if fixture and (data['captures'] or data.get('metrics')):
        raise ValueError('Synthetic data cannot verify forecasts')
    if not isinstance(data.get('metrics'),list) or len(data['metrics']) > len(MODELS)*len(HORIZONS)*len(FIELDS)*len(STATIONS):
        raise ValueError('Invalid verification metric bound')
    if history is not None and data['metrics'] != _score(data['captures'],history.get('records',[]),history.get('conflicts',[]),now):
        raise ValueError('Verification metrics do not match observed evidence')
