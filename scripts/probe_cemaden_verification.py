"""Bounded one-off probe, never publish or persist source measurements."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from observatorio.analysis import moment
from observatorio.cemaden_auth import SgaaSession, SgaaAuthError
from observatorio.cemaden_verification_probe import probe


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--target',action='append',required=True)
    parser.add_argument('--raw-transport',choices=('paged','csv'),default='paged')
    args=parser.parse_args()
    now=datetime.now(timezone.utc)
    targets=[moment(v) for v in args.target]
    if len(targets)!=2 or any(not t or not now-timedelta(days=7)<=t<=now-timedelta(hours=2) for t in targets):
        print('Cemaden historical probe: targets outside bounded diagnostic window')
        return 2
    # Never overlap the earlier PED request budget in the same publication.
    contract=json.loads(os.environ.get('PUBLICATION_AUDIT_CONTRACT','null'))
    stamp=moment(contract.get('publication_at')) if isinstance(contract,dict) else None
    if not stamp or stamp>now or now-stamp>timedelta(minutes=30):
        print('Cemaden historical probe: missing current publication clock; not attempted')
        return 2
    wait=max(0,61-(now-stamp).total_seconds())
    if wait:
        time.sleep(wait)
    email=os.environ.get('CEMADEN_PED_EMAIL','')
    password=os.environ.get('CEMADEN_PED_PASSWORD','')
    try:
        token=SgaaSession(email,password).token() if email and password else os.environ.get('CEMADEN_PED_TOKEN','')
    except SgaaAuthError:
        print('Cemaden historical probe: authentication unavailable')
        return 1
    if not token:
        print('Cemaden historical probe: not configured')
        return 1
    result=probe(targets,token,raw_transport=args.raw_transport)
    print('Cemaden historical probe: '+json.dumps(result,separators=(',',':')))
    complete=len(result)==2 and all(row.get('aggregate_status')=='response' and row.get('raw_status') in ('complete','csv_response') for row in result)
    return 0 if complete else 1


if __name__=='__main__':
    raise SystemExit(main())
