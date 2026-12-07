"""Read-only public delivery and verification feasibility checks.

No external meteorological request, raw observation export, new history or
risk decision. The digest covers small operational products only.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .analysis import iso, moment
from .data_budget import RECOVERY_LIMITS
from .forecast_verification import STATIONS, FIELDS, RETENTION_DAYS, MIN_PAIRS, _eligible_observations

from .notification_context import FILE_NAME as NOTIFICATION_FILE, FLAG as NOTIFICATION_FLAG
from .dashboard_distribution import FILE_NAME as SUMMARY_FILE, FLAG as SUMMARY_FLAG
from .dashboard_series import FILE_NAME as SERIES_FILE, FLAG as SERIES_FLAG

BASE = 'https://guimig.github.io/criseclimatica/data/'
FILES = ('latest.json', 'system_health.json', 'forecast_verification.json', NOTIFICATION_FILE, SUMMARY_FILE, SERIES_FILE)
ATTEMPTS = 4


def _read_local(path):
    limit = RECOVERY_LIMITS[path.name]
    with path.open('rb') as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f'Audit file too large: {path.name}')
    return raw


def prepare_contract(data_dir: Path):
    raw = {name: _read_local(data_dir / name) for name in FILES}
    payloads = {name: json.loads(content) for name, content in raw.items()}
    latest = payloads['latest.json']
    stamp = latest.get('generated_at')
    if not moment(stamp) or iso(moment(stamp)) != stamp:
        raise ValueError('Invalid staged publication time')
    if not all(isinstance(p,dict) and p.get('fixture_mode') is not True
               and p.get('generated_at') == stamp and p.get('publication_at') == stamp
               for p in payloads.values()):
        raise ValueError('Cannot audit mixed or synthetic publication')
    if not all(latest.get(flag) is True for flag in ('system_health_published','forecast_verification_published',NOTIFICATION_FLAG,SUMMARY_FLAG,SERIES_FLAG)):
        raise ValueError('Missing required operational product flags')
    return {'publication_at':stamp,
            'sha256':{name:hashlib.sha256(content).hexdigest() for name,content in raw.items()}}


def validate_contract(contract):
    if (not isinstance(contract, dict) or set(contract) != {'publication_at','sha256'}
            or not moment(contract.get('publication_at'))
            or iso(moment(contract['publication_at'])) != contract['publication_at']
            or not isinstance(contract['sha256'],dict)
            or set(contract['sha256']) != set(FILES)
            or any(not isinstance(v,str) or not re.fullmatch(r'[0-9a-f]{64}',v)
                   for v in contract['sha256'].values())):
        raise ValueError('Invalid public delivery audit contract')


def fetch_public(name):
    if name not in FILES:
        raise ValueError('Unexpected audit file')
    limit = RECOVERY_LIMITS[name]
    url = BASE+name
    request = Request(url+'?delivery_check='+str(time.time_ns()), headers={
        'Accept':'application/json', 'Cache-Control':'no-cache',
        'User-Agent':'criseclimatica-delivery-audit/1'})
    with urlopen(request, timeout=8) as response:
        if response.geturl().split('?',1)[0] != url:
            raise ValueError('Unexpected public delivery redirect')
        raw = response.read(limit+1)
    if len(raw)>limit:
        raise ValueError('Public product exceeds recovery limit')
    return raw


def _mismatch_diagnostic(raw, expected):
    # A digest mismatch is never accepted, even if the decoded clock agrees.
    # Log only fixed reason codes and validated clocks, never response bodies.
    try:
        product = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return {'reason':'invalid_json'}
    if not isinstance(product, dict):
        return {'reason':'invalid_identity'}
    if product.get('fixture_mode') is True:
        return {'reason':'fixture_product'}
    generated, published = product.get('generated_at'), product.get('publication_at')
    if not isinstance(generated,str) or not isinstance(published,str):
        return {'reason':'invalid_identity'}
    stamp = moment(published)
    if not stamp or iso(stamp)!=published or not moment(generated) or iso(moment(generated))!=generated:
        return {'reason':'invalid_identity'}
    if generated != published:
        return {'reason':'mixed_identity'}
    expected_stamp = moment(expected)
    reason = ('older_publication' if stamp<expected_stamp else
              'newer_publication' if stamp>expected_stamp else 'same_generation_digest_mismatch')
    return {'reason':reason,'observed_publication_at':published}


def verify_delivery(contract, *, fetch=fetch_public, sleep=time.sleep):
    validate_contract(contract)
    unresolved = list(FILES)
    diagnostics=[]
    # Verify the same attempt for all selected products; never assemble a
    # success from separate cache generations or change the expected digest.
    for attempt in range(1, ATTEMPTS+1):
        unresolved=[]
        for name in FILES:
            failure=None
            try:
                raw=fetch(name)
                if not isinstance(raw,bytes):
                    failure={'reason':'invalid_response'}
                elif len(raw)>RECOVERY_LIMITS[name]:
                    failure={'reason':'oversized_product'}
                elif hashlib.sha256(raw).hexdigest()!=contract['sha256'][name]:
                    failure=_mismatch_diagnostic(raw,contract['publication_at'])
            except HTTPError as exc:
                failure={'reason':'http_error'}
                if type(exc.code) is int and 100<=exc.code<=599:
                    failure['http_status']=exc.code
            except TimeoutError:
                failure={'reason':'timeout'}
            except OSError:
                failure={'reason':'network_error'}
            except (ValueError, TypeError):
                failure={'reason':'invalid_response'}
            if failure:
                unresolved.append(name)
                diagnostics.append({'attempt':attempt,'product':name,**failure})
        if not unresolved:
            result={'status':'verified','publication_at':contract['publication_at'],
                    'products':list(FILES),'attempt':attempt}
            if diagnostics:
                result['attempt_diagnostics']=diagnostics
            return result
        if attempt<ATTEMPTS:
            sleep(5*attempt)
    return {'status':'not_verified','publication_at':contract['publication_at'],
            'unverified_products':unresolved,'attempt':ATTEMPTS,
            'attempt_diagnostics':diagnostics}


def feasibility(history, verification, stamp):
    """Historical availability on the prescribed clock grid, not forecast skill.

    Do not infer that an absent hourly endpoint means zero rain or a failed
    station. Count only complete, compatible records already published.
    """
    now=moment(stamp)
    if not now:
        raise ValueError('Invalid feasibility clock')
    first=now-timedelta(days=RETENTION_DAYS)
    end=now-timedelta(hours=2)
    cursor=first.replace(hour=(first.hour//6)*6,minute=0,second=0,microsecond=0)
    targets=[]
    while cursor<=end:
        if cursor>=first:
            targets.append(cursor)
        cursor+=timedelta(hours=6)
    obs=_eligible_observations(history.get('records',[]),history.get('conflicts',[]),now)
    rows=[]
    for station in STATIONS:
        for forecast_field,(field,_,_,_) in FIELDS.items():
            clocks={moment(t) for s,f,t in obs if s==station and f==field and first<=moment(t)<=now}
            matched=sum(any(abs((t-target).total_seconds()) <= (0 if field=='rain_1h_mm' else 300)
                            for t in clocks) for target in targets)
            rows.append({'station':station,'variable':forecast_field,
                         'grid_targets':len(targets),'compatible_archived_targets':matched,
                         'eligible_records':len(clocks),'first_at':iso(min(clocks)) if clocks else None,
                         'last_at':iso(max(clocks)) if clocks else None})
    metrics=verification.get('metrics',[])
    return {'kind':'retained_observation_availability_not_forecast_skill',
            'grid_basis':'UTC 00/06/12/18; target ends 2h before evaluation',
            'retention_days':RETENTION_DAYS,'rows':rows,
            'captured_forecasts':len(verification.get('captures',[])),
            'metric_groups':len(metrics),
            'groups_with_minimum_pairs':sum(m.get('matched',0)>=MIN_PAIRS for m in metrics)}
