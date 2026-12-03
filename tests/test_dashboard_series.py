import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.dashboard_series import project, validate_product, FLAG, KIND, CAMPUS_KEYS
from observatorio.notification_context import SOURCE_KIND

STAMP='2026-12-03T14:00:00Z'


def source():
    sample={'time':STAMP,'value':0,'interval_minutes':5,'count':1,'minimum':0,'maximum':0,'instrument_quality':'unknown'}
    record={'source':'ifc','station':'ifc-araquari','variable':'temperature_c','end_at':STAMP,
            'value':0,'instrument_quality':'unknown','method':'historical','extra':'unused'}
    return {'schema_version':1,'kind':SOURCE_KIND,'location_id':'araquari','decision_automated':False,
            'generated_at':STAMP,'publication_at':STAMP,'forecast_series':[{'time':STAMP,'precipitation_mm':0}],
            'risk_classification':{'level':'amarelo'},'synthesis':{
                'campus_history':{'version':1,'series':{'temperature':[sample],'humidity':[sample],
                                                       'rain_1h':[],'wind_gust':[sample]}},
                'observation_history':[record,{**record,'source':'cemaden'},{**record,'variable':'humidity_pct'},
                                       {**record,'variable':'rain_24h_mm','value':None}]}}


class ChartDistributionTests(unittest.TestCase):
    def test_projection_preserves_order_zero_null_quality_and_missing_series(self):
        dashboard=source()
        before=copy.deepcopy(dashboard)
        result=project(dashboard)
        self.assertEqual(dashboard,before)
        self.assertEqual(result['kind'],KIND)
        self.assertEqual(result['forecast_series'],dashboard['forecast_series'])
        self.assertEqual(result['series_contract']['campus_series_keys'],list(CAMPUS_KEYS))
        self.assertEqual(set(result['synthesis']['campus_history']['series']),{'temperature','rain_1h','wind_gust'})
        self.assertEqual(result['synthesis']['campus_history']['series']['temperature'],
                         dashboard['synthesis']['campus_history']['series']['temperature'])
        fallback=result['synthesis']['observation_history']
        self.assertEqual(len(fallback),2)
        self.assertEqual([x['value'] for x in fallback],[0,None])
        self.assertEqual(fallback[0]['instrument_quality'],'unknown')
        self.assertNotIn('extra',fallback[0])
        self.assertNotIn('risk_classification',result)
        validate_product(result,dashboard,{FLAG:True,'generated_at':STAMP,'publication_at':STAMP})

    def test_validator_rejects_divergence_mixed_identity_and_fixture(self):
        dashboard=source()
        manifest={FLAG:True,'generated_at':STAMP,'publication_at':STAMP}
        for key,value in [('fixture_mode',True),('publication_at','older'),('forecast_series',[])]:
            with self.assertRaises(ValueError):
                validate_product({**project(dashboard),key:value},dashboard,manifest)
        result=copy.deepcopy(project(dashboard))
        result['synthesis']['observation_history'][0]['instrument_quality']='confirmed'
        with self.assertRaises(ValueError):validate_product(result,dashboard,manifest)
        with self.assertRaises(ValueError):validate_product(project(dashboard),dashboard,{**manifest,FLAG:False})
        with self.assertRaises(ValueError):validate_product(project(dashboard),dashboard,{**manifest,'generated_at':'older'})
        dashboard['fixture_mode']=True
        validate_product(project(dashboard),dashboard,manifest,fixture=True)
        with self.assertRaises(ValueError):validate_product(project(dashboard),dashboard,manifest)

    def test_empty_and_invalid_campus_series(self):
        dashboard=source()
        dashboard['synthesis']['campus_history']['series']={}
        dashboard['synthesis']['observation_history']=[]
        dashboard['forecast_series']=[]
        self.assertEqual(project(dashboard)['synthesis']['campus_history']['series'],{})
        dashboard['synthesis']['campus_history']['series']['rain_1h']=None
        with self.assertRaises(ValueError):project(dashboard)


if __name__=='__main__':unittest.main()
