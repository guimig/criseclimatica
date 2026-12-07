import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.analysis import iso
from observatorio.multisource import evidence
from observatorio.publication_audit import FILES, prepare_contract, verify_delivery, feasibility, STATIONS

NOW=datetime(2026,12,2,12,tzinfo=timezone.utc)
STAMP=iso(NOW)


class PublicAuditTests(unittest.TestCase):
    def staged(self, root):
        payload={'generated_at':STAMP,'publication_at':STAMP,'fixture_mode':False,
                 'system_health_published':True,'forecast_verification_published':True,'notification_context_published':True,'dashboard_summary_published':True,'dashboard_series_published':True}
        raw={}
        for name in FILES:
            raw[name]=json.dumps({**payload,'name':name}).encode()
            (root/name).write_bytes(raw[name])
        return raw

    def test_digest_checks_all_products_in_same_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); raw=self.staged(root)
            c=prepare_contract(root)
        self.assertEqual(verify_delivery(c,fetch=raw.__getitem__,sleep=Mock())['status'],'verified')
        state={'calls':0}
        def fetch(name):
            state['calls']+=1
            return b'previous cache' if state['calls']==2 else raw[name]
        sleep=Mock()
        r=verify_delivery(c,fetch=fetch,sleep=sleep)
        self.assertEqual((r['status'],r['attempt'],state['calls']),('verified',2,2*len(FILES)))
        sleep.assert_called_once_with(5)
        self.assertEqual(r['attempt_diagnostics'],[{'attempt':1,'product':FILES[1],'reason':'invalid_json'}])

    def test_wrong_generation_or_network_failure_is_not_verified(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);raw=self.staged(root);c=prepare_contract(root)
        def fetch(name):
            if name=='system_health.json':raise OSError('timeout')
            return b'mixed publication' if name=='latest.json' else raw[name]
        r=verify_delivery(c,fetch=fetch,sleep=Mock())
        self.assertEqual(r['status'],'not_verified')
        self.assertEqual(r['unverified_products'],['latest.json','system_health.json'])
        with self.assertRaises(ValueError):verify_delivery({**c,'sha256':{}},fetch=fetch)

    def test_diagnostics_are_bounded_safe_and_do_not_relax_digest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);raw=self.staged(root);c=prepare_contract(root)
        older=iso(NOW-timedelta(minutes=30));newer=iso(NOW+timedelta(minutes=30))
        def fetch(name):
            index=FILES.index(name)
            if index==0:
                return json.dumps({'generated_at':older,'publication_at':older,'secret':'must-not-log'}).encode()
            if index==1:
                return json.dumps({'generated_at':newer,'publication_at':newer}).encode()
            if index==2:
                return raw[name]+b' '
            if index==3:
                return json.dumps({'generated_at':STAMP,'publication_at':older}).encode()
            if index==4:
                raise HTTPError('https://example.org/private?token=must-not-log',503,'must-not-log',None,None)
            raise TimeoutError('must-not-log')
        sleep=Mock();result=verify_delivery(c,fetch=fetch,sleep=sleep)
        self.assertEqual(result['status'],'not_verified')
        self.assertEqual(result['unverified_products'],list(FILES))
        self.assertEqual(len(result['attempt_diagnostics']),24)
        self.assertEqual([r['reason'] for r in result['attempt_diagnostics'][:6]],
            ['older_publication','newer_publication','same_generation_digest_mismatch',
             'mixed_identity','http_error','timeout'])
        self.assertEqual(result['attempt_diagnostics'][0]['observed_publication_at'],older)
        self.assertEqual(result['attempt_diagnostics'][4]['http_status'],503)
        self.assertNotIn('must-not-log',json.dumps(result))
        self.assertEqual([x.args for x in sleep.call_args_list],[(5,),(10,),(15,)])

    def test_no_fixture_or_mixed_staged_contract(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.staged(root)
            path=root/'forecast_verification.json'
            p=json.loads(path.read_text());p['fixture_mode']=True
            path.write_text(json.dumps(p))
            with self.assertRaises(ValueError):prepare_contract(root)
            p['fixture_mode']=False;p['publication_at']=iso(NOW-timedelta(hours=1))
            path.write_text(json.dumps(p))
            with self.assertRaises(ValueError):prepare_contract(root)

    def test_feasibility_preserves_exact_rain_and_temperature_tolerance(self):
        a,b=STATIONS[:2];target=NOW-timedelta(hours=6)
        rows=[evidence('cemaden',a,'rain_1h_mm',0,iso(target),hours=1,unit='mm'),
              evidence('cemaden',b,'rain_1h_mm',4,iso(target+timedelta(minutes=1)),hours=1,unit='mm'),
              evidence('cemaden',a,'temperature_c',20,iso(target+timedelta(minutes=5)),unit='°C'),
              evidence('cemaden',b,'temperature_c',21,iso(target+timedelta(minutes=6)),unit='°C'),
              evidence('cemaden',a,'rain_1h_mm',1,iso(NOW),hours=1,unit='mm')]
        result=feasibility({'records':rows},{'captures':[],'metrics':[]},STAMP)
        r={(x['station'],x['variable']):x for x in result['rows']}
        self.assertEqual(r[a,'precipitation_mm']['compatible_archived_targets'],1)
        self.assertEqual(r[b,'precipitation_mm']['compatible_archived_targets'],0)
        self.assertEqual(r[a,'temperature_c']['compatible_archived_targets'],1)
        self.assertEqual(r[b,'temperature_c']['compatible_archived_targets'],0)
        self.assertEqual(r[a,'precipitation_mm']['eligible_records'],2)
        self.assertEqual(result['groups_with_minimum_pairs'],0)
        conflict={'station':a,'variable':'rain_1h_mm','end_at':iso(target)}
        result=feasibility({'records':rows,'conflicts':[conflict]}, {},STAMP)
        self.assertEqual(result['rows'][0]['compatible_archived_targets'],0)


if __name__=='__main__':unittest.main()
