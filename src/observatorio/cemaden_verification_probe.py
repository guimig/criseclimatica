"""One-off official PED diagnostics; no records enter the operational archive.

The accumulated-history endpoint calculates a window at the requested
reference. Raw paginated data are used only to inspect temporal coverage;
neither an aggregate nor an aligned candidate is admitted to forecast scores.
"""
from __future__ import annotations

import csv
import io
import json
import math
import unicodedata
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .analysis import iso, valid_number
from .cemaden import _timestamp as ped_timestamp
from .forecast_verification import STATIONS
from .cemaden_rate import PedRateLimiter

BASE = 'https://sws.cemaden.gov.br/PED/rest/'
ACCUM = 'pcds-acum/acumulados-historicos'
RAW = 'pcds/pcds-dados-pg'
PAGE = 'controle-paginacao/pagina'
CSV = 'pcds/dados_rede'
IBGE = '4201307'
MAX_BYTES = 500_000
MAX_PAGES = 3
MAX_ROWS = 1800


class ProbeError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(path, token, params):
    if (path not in (ACCUM, RAW, PAGE, CSV) or not isinstance(token,str)
            or not 1 <= len(token) <= 4096 or any(c.isspace() for c in token)):
        raise ProbeError('invalid_request')
    req = Request(BASE+path+'?'+urlencode(params),headers={
        'token':token,'Accept':'text/csv' if path==CSV else 'application/json',
        'User-Agent':'criseclimatica/verification-probe (read-only)'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=10) as response:
            if response.status != 200:
                raise ProbeError(f'http_{response.status}')
            data=response.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES:
            raise ProbeError('response_too_large')
        return parse_csv(data) if path==CSV else json.loads(data.decode('utf-8'))
    except HTTPError as exc:
        raise ProbeError('access_restricted' if exc.code in (401,403)
                         else 'rate_limited' if exc.code==429 else f'http_{exc.code}') from None
    except (URLError,OSError,UnicodeError,ValueError):
        raise ProbeError('unavailable_or_invalid_json') from None


def _header(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold())
                   if c.isascii() and c.isalnum())


def parse_csv(data):
    """Legacy compatibility transport: recognize only explicit source columns.

    Scope can be supplied by the documented, restrictive request filters if
    omitted from CSV. Such rows are diagnostic only, not validated evidence.
    Never log raw headers, values, cursors, or the CSV body.
    """
    try:
        try:
            text=data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text=data.decode('latin-1')
        if not text.strip():
            raise ProbeError('empty_csv')
        dialect=csv.Sniffer().sniff(text.splitlines()[0],delimiters=';,\\t')
        reader=csv.DictReader(io.StringIO(text,newline=''),dialect=dialect)
        fields={}
        aliases={'codestacao':'codestacao','codigoestacao':'codestacao','codigo':'codestacao',
                 'datahora':'datahora','valor':'valor','qualificacao':'qualificacao',
                 'uf':'uf','idsensor':'id_sensor','sensor':'id_sensor',
                 'codibge':'codibge','codigomunicipio':'codibge'}
        for name in reader.fieldnames or []:
            key=aliases.get(_header(name))
            if not key:
                continue
            if key in fields:
                raise ProbeError('ambiguous_csv_schema')
            fields[key]=name
        if not {'codestacao','datahora','valor'}.issubset(fields):
            return {'status':'unrecognized_csv_schema','rows':[],
                    'recognized_fields':sorted(fields),'scope_from_request':[]}
        scope=[key for key in ('uf','id_sensor','codibge') if key not in fields]
        rows=[]
        invalid=0
        count=0
        for row in reader:
            count+=1
            if count>MAX_ROWS:
                raise ProbeError('too_many_rows')
            if None in row or any(row.get(v) is None for v in fields.values()):
                invalid+=1;continue
            values={k:row[v].strip() for k,v in fields.items()}
            if values['codestacao'] not in STATIONS:
                continue
            if (values.get('uf','SC').upper()!='SC' or values.get('id_sensor','10')!='10'
                    or values.get('codibge',IBGE)!=IBGE):
                invalid+=1;continue
            try:
                number=float(values['valor'].replace(',','.'))
                if not math.isfinite(number) or not 0<=number<=500 or not ped_timestamp(values['datahora']):
                    raise ValueError
            except (ValueError,TypeError,OverflowError):
                invalid+=1;continue
            rows.append({'codestacao':values['codestacao'],'datahora':values['datahora'],
                         'valor':number,'uf':'SC','id_sensor':10,
                         'qualificacao':values.get('qualificacao')})
        return {'status':'csv_response' if not invalid else 'csv_response_with_invalid_rows',
                'rows':rows,'recognized_fields':sorted(fields),'scope_from_request':scope,
                'returned_rows':count,'invalid_rows':invalid}
    except csv.Error:
        raise ProbeError('invalid_csv') from None


def collect_csv(call,start,target):
    data=call(CSV,{'rede':'11','uf':'SC','municipio':IBGE,'sensor':'10',
                   'inicio':start.strftime('%Y%m%d%H%M'),'fim':target.strftime('%Y%m%d%H%M')})
    if not isinstance(data,dict) or not isinstance(data.get('rows'),list):
        raise ProbeError('invalid_csv_contract')
    rows=data['rows']
    meta={k:v for k,v in data.items() if k!='rows'}
    # A complete CSV response is not a complete hour of measurements.
    # Even a plausible sum remains outside the forecast evaluator.
    return rows,data.get('status')=='csv_response',meta


def collect_pages(call, start, target):
    args={'rede':'11','codibge':IBGE,'sensor':'10',
          'datainicio':start.strftime('%Y%m%d%H%M'),'datafim':target.strftime('%Y%m%d%H%M')}
    rows=[]
    path=RAW
    seen=set()
    for page in range(MAX_PAGES):
        data=call(path,args)
        if not isinstance(data,dict) or not isinstance(data.get('data'),list):
            raise ProbeError('invalid_page')
        page_rows=data['data']
        if len(rows)+len(page_rows)>MAX_ROWS:
            raise ProbeError('too_many_rows')
        # Scroll IDs may be reused by the service. Detect a repeated page,
        # not a repeated cursor, and keep the hard page limit.
        signature=json.dumps(page_rows,sort_keys=True,separators=(',',':'))
        if page_rows and signature in seen:
            return rows, False, page+1
        seen.add(signature)
        rows.extend(page_rows)
        scroll=data.get('scroll')
        if not page_rows or not scroll:
            return rows, True, page+1
        if not isinstance(scroll,str) or len(scroll)>2048:
            return rows, False, page+1
        path=PAGE;args={'scroll':scroll}
    return rows, False, MAX_PAGES


def summarize(target, aggregates, raw, complete):
    start=target-timedelta(hours=1)
    acc={}
    conflicts=set()
    for row in aggregates:
        if not isinstance(row,dict):
            continue
        code=row.get('codestacao')
        if code not in STATIONS or str(row.get('codibge'))!=IBGE:
            continue
        val=row.get('acc1hr')
        if not valid_number(val,0,500):
            continue
        if code in acc and acc[code]!=val:
            conflicts.add(code)
        acc[code]=val
    stations={s:{} for s in STATIONS}
    raw_conflicts=set()
    for row in raw:
        if not isinstance(row,dict):
            continue
        code=row.get('codestacao')
        if code not in stations or row.get('uf')!='SC' or row.get('id_sensor')!=10:
            continue
        # PED documents naive UTC clocks; use the existing provider parser.
        t=ped_timestamp(row.get('datahora'))
        if not t or not start<=t<=target or not valid_number(row.get('valor'),0,500):
            continue
        quality=row.get('qualificacao')
        quality=quality if isinstance(quality,str) and len(quality)==4 and quality.isascii() and quality.isdigit() else 'unknown'
        value=(row['valor'],quality)
        if t in stations[code] and stations[code][t]!=value:
            raw_conflicts.add(code)
        stations[code][t]=value
    expected=[start+timedelta(minutes=10*i) for i in range(7)]
    result=[]
    for code,points in stations.items():
        clocks=sorted(points)
        same_grid=clocks==expected
        zero_pattern=clocks==[start,target] and points[target][0]==0
        code_counts={}
        for _,quality in points.values():
            code_counts[quality]=code_counts.get(quality,0)+1
        candidate=(round(sum(points[t][0] for t in expected[1:]),3)
                   if complete and same_grid and code not in raw_conflicts
                   and all(q=='0000' for _,q in points.values()) else None)
        aggregate=acc.get(code) if code not in conflicts else None
        result.append({'station':code,'reported_accumulation_mm':aggregate,
                       'aggregate_status':'conflict' if code in conflicts else 'reported' if aggregate is not None else 'missing_or_invalid',
                       'raw_count':len(clocks),'raw_conflict':code in raw_conflicts,
                       'start_boundary':start in points,'end_boundary':target in points,
                       'all_seven_10min_clocks':same_grid,'hourly_zero_pattern_unproven':zero_pattern,
                       'quality_codes_as_reported':code_counts,
                       'largest_gap_minutes':max(((b-a).total_seconds()/60 for a,b in zip(clocks,clocks[1:])),default=None),
                       'candidate_sum_mm_not_validated':candidate,
                       'candidate_difference_mm':round(candidate-aggregate,3) if candidate is not None and aggregate is not None else None,
                       'eligible_for_forecast_scores':False})
    return result


def probe(targets, token, *, fetch=request, limiter=None, raw_transport='paged'):
    if raw_transport not in ('paged','csv'):
        raise ValueError('Unknown historical transport')
    if len(targets)!=2 or len(set(targets))!=2 or any(t.minute or t.second or t.microsecond or t.utcoffset()!=timedelta(0) for t in targets):
        raise ValueError('Exactly two distinct UTC hourly endpoints required')
    limiter=limiter or PedRateLimiter(limit=9,window=61)
    def call(path,args):
        limiter.acquire()
        return fetch(path,token,args)
    output=[]
    for target in targets:
        result={'target_at':iso(target),'kind':'diagnostic_not_verified_observation','raw_transport':raw_transport}
        try:
            aggregates=call(ACCUM,{'codibge':IBGE,'data':target.strftime('%Y%m%d%H%M'),'formato':'JSON'})
            if not isinstance(aggregates,list) or len(aggregates)>300:
                raise ProbeError('invalid_aggregate')
            result['aggregate_status']='response'
        except ProbeError as exc:
            aggregates=[];result['aggregate_status']=str(exc)
            if str(exc) in ('access_restricted','rate_limited'):
                output.append(result);break
        try:
            if raw_transport=='csv':
                raw,complete,metadata=collect_csv(call,target-timedelta(hours=1),target)
                result.update(raw_status=metadata.get('status'),raw_pages=None,csv_diagnostics=metadata)
            else:
                raw,complete,pages=collect_pages(call,target-timedelta(hours=1),target)
                result.update(raw_status='complete' if complete else 'bounded_incomplete',raw_pages=pages)
        except ProbeError as exc:
            raw=[];complete=False;result.update(raw_status=str(exc),raw_pages=None)
            if str(exc) in ('access_restricted','rate_limited'):
                result['stations']=summarize(target,aggregates,raw,complete);output.append(result);break
        result['stations']=summarize(target,aggregates,raw,complete)
        output.append(result)
    return output
