import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.dashboard_distribution import project,validate_product,KIND,FLAG
from observatorio.notification_context import SOURCE_KIND

STAMP='2026-12-02T17:12:19Z'


def dashboard():
    return {'schema_version':1,'kind':SOURCE_KIND,'location_id':'araquari','decision_automated':False,
            'generated_at':STAMP,'publication_at':STAMP,
            'risk_classification':{'level':'amarelo'},'forecast_series':[{'precipitation_mm':0}],
            'bordering_notice_context':{'notices':[]},
            'synthesis':{'observations':[{'value':0}],'statistics':{'rain':{'mean':0}},
                         'observation_history':[{'value':0}],'campus_history':{'series':{}},
                         'campus_context':{'rain_reconstruction':{'windows':[{'value':0}]}}}}


class DistributionTests(unittest.TestCase):
    def test_projection_exact_and_does_not_mutate_or_replace_missing_series_with_zero(self):
        source=dashboard();before=copy.deepcopy(source)
        summary=project(source)
        self.assertEqual(source,before)
        self.assertEqual(summary['kind'],KIND)
        self.assertEqual(summary['risk_classification'],source['risk_classification'])
        self.assertEqual(summary['bordering_notice_context'],source['bordering_notice_context'])
        self.assertEqual(summary['synthesis']['observations'],source['synthesis']['observations'])
        self.assertNotIn('forecast_series',summary)
        self.assertNotIn('observation_history',summary['synthesis'])
        self.assertNotIn('campus_history',summary['synthesis'])
        self.assertFalse(summary['distribution']['series_included'])
        validate_product(summary,source,{FLAG:True,'publication_at':STAMP})

    def test_mixed_generation_tampered_risk_and_missing_capability_are_refused(self):
        source=dashboard();summary=copy.deepcopy(project(source))
        summary['risk_classification']['level']='verde'
        with self.assertRaises(ValueError):validate_product(summary,source,{FLAG:True,'publication_at':STAMP})
        with self.assertRaises(ValueError):validate_product(project(source),source,{FLAG:False,'publication_at':STAMP})
        with self.assertRaises(ValueError):validate_product(project(source),source,{FLAG:True,'publication_at':'2026-12-02T17:00:00Z'})
        with self.assertRaises(ValueError):project({**source,'forecast_series':None})

    def test_fixture_keeps_explicit_mode(self):
        source={**dashboard(),'fixture_mode':True}
        summary=project(source)
        self.assertTrue(summary['fixture_mode'])
        validate_product(summary,source,{FLAG:True,'publication_at':STAMP},fixture=True)
        with self.assertRaises(ValueError):validate_product(summary,source,{FLAG:True,'publication_at':STAMP})


if __name__=='__main__':unittest.main()
