import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.notification_context import project,validate_product,FLAG,KIND,SOURCE_KIND

STAMP='2026-12-02T16:30:00Z'


def dashboard(fixture=False):
    return {'schema_version':1,'kind':SOURCE_KIND,'location_id':'araquari','decision_automated':False,
            'generated_at':STAMP,'publication_at':STAMP,'fixture_mode':fixture,
            'risk_classification':{'generated_at':STAMP,'level':'amarelo','candidates':[{'id':'r1'}]},
            'bordering_notice_context':{'checked_at':STAMP,'notices':[{'id':'b1'}]},
            'synthesis':{'observation_history':[{'data':'large'}]},'other':'not needed'}


def manifest():
    return {'generated_at':STAMP,'publication_at':STAMP,FLAG:True}


class NotificationContextTests(unittest.TestCase):
    def test_projection_excludes_large_histories_preserves_all_evidence(self):
        d=dashboard();p=project(d)
        self.assertEqual(p['kind'],KIND)
        self.assertEqual(p['source_kind'],SOURCE_KIND)
        self.assertEqual(p['risk_classification'],d['risk_classification'])
        self.assertEqual(p['bordering_notice_context'],d['bordering_notice_context'])
        self.assertNotIn('synthesis',p)
        self.assertNotIn('other',p)
        validate_product(p,d,manifest())

    def test_tampered_evidence_mixed_generation_and_missing_flag_are_refused(self):
        d=dashboard();p=copy.deepcopy(project(d))
        p['risk_classification']['level']='verde'
        with self.assertRaises(ValueError):validate_product(p,d,manifest())
        with self.assertRaises(ValueError):validate_product(project(d),d,{**manifest(),FLAG:False})
        with self.assertRaises(ValueError):validate_product(project(d),d,{**manifest(),'publication_at':'2026-12-02T16:00:00Z'})
        with self.assertRaises(ValueError):validate_product({**project(d),'bordering_notice_context':{}},d,manifest())

    def test_fixture_and_source_contract(self):
        d=dashboard(True);p=project(d)
        self.assertTrue(p['fixture_mode'])
        validate_product(p,d,manifest(),fixture=True)
        with self.assertRaises(ValueError):validate_product(p,d,manifest())
        with self.assertRaises(ValueError):project({**d,'decision_automated':True})
        with self.assertRaises(ValueError):project({**d,'bordering_notice_context':{'checked_at':'2026-12-02T16:00:00Z'}})


if __name__=='__main__':unittest.main()
