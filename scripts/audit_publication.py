"""Prepare digest contract before upload, verify public delivery after deploy."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from observatorio.publication_audit import prepare_contract, verify_delivery, feasibility


def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_subparsers(dest='mode',required=True)
    prep=mode.add_parser('prepare')
    prep.add_argument('--output',type=Path,default=ROOT/'dist')
    prep.add_argument('--github-output',type=Path,required=True)
    mode.add_parser('verify')
    args=parser.parse_args()
    if args.mode=='prepare':
        data=args.output/'data'
        contract=prepare_contract(data)
        history=json.loads((data/'multisource_history.json').read_text(encoding='utf-8'))
        verification=json.loads((data/'forecast_verification.json').read_text(encoding='utf-8'))
        availability=feasibility(history,verification,contract['publication_at'])
        print('Forecast verification feasibility: '+json.dumps(availability,separators=(',',':')))
        with args.github_output.open('a',encoding='utf-8') as f:
            f.write('audit_contract='+json.dumps(contract,separators=(',',':'))+'\n')
        print('Prepared public delivery digest: '+contract['publication_at'])
        return 0
    contract=json.loads(os.environ.get('PUBLICATION_AUDIT_CONTRACT','null'))
    result=verify_delivery(contract)
    print('Public delivery audit: '+json.dumps(result,separators=(',',':')))
    return 0 if result['status']=='verified' else 1


if __name__=='__main__':
    raise SystemExit(main())
