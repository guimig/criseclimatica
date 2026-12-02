import sys
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.cemaden_verification_probe import (probe, summarize, collect_pages, ACCUM, RAW, PAGE, STATIONS, ProbeError)

TARGET=datetime(2026,12,2,12,tzinfo=timezone.utc)
CODE=STATIONS[0]


def raw(t,value=0,code=CODE,quality='0000'):
    return {'codestacao':code,'uf':'SC','id_sensor':10,'datahora':t.strftime('%Y-%m-%d %H:%M'),'valor':value,'qualificacao':quality}


class HistoricalProbeTests(unittest.TestCase):
    def test_aligned_raw_candidate_not_admitted_to_scores(self):
        rows=[raw(TARGET-timedelta(minutes=10*i),1) for i in range(7)]
        acc=[{'codestacao':CODE,'codibge':4201307,'acc1hr':6}]
        a=summarize(TARGET,acc,rows,True)[0]
        self.assertEqual(a['candidate_sum_mm_not_validated'],6)
        self.assertEqual(a['candidate_difference_mm'],0)
        self.assertFalse(a['eligible_for_forecast_scores'])
        self.assertIsNone(summarize(TARGET,acc,rows,False)[0]['candidate_sum_mm_not_validated'])
        self.assertIsNone(summarize(TARGET,acc,rows+[raw(TARGET,9)],True)[0]['candidate_sum_mm_not_validated'])
        self.assertIsNone(summarize(TARGET,acc,rows[:-1],True)[0]['candidate_sum_mm_not_validated'])

    def test_zero_and_absent_have_distinct_meanings(self):
        acc=[{'codestacao':CODE,'codibge':'4201307','acc1hr':0}]
        a,b,_=summarize(TARGET,acc,[raw(TARGET-timedelta(hours=1)),raw(TARGET)],True)
        self.assertEqual(a['reported_accumulation_mm'],0)
        self.assertTrue(a['hourly_zero_pattern_unproven'])
        self.assertIsNone(a['candidate_sum_mm_not_validated'])
        self.assertIsNone(b['reported_accumulation_mm'])
        self.assertFalse(a['eligible_for_forecast_scores'])

    def test_bounded_pages_and_no_false_completion(self):
        call=Mock(side_effect=[{'data':[raw(TARGET)],'scroll':'1'},{'data':[],'scroll':'2'}])
        rows,complete,n=collect_pages(call,TARGET-timedelta(hours=1),TARGET)
        self.assertEqual((len(rows),complete,n),(1,True,2))
        self.assertEqual(call.call_args_list[1].args,(PAGE,{'scroll':'1'}))
        call=Mock(side_effect=[{'data':[raw(TARGET-timedelta(minutes=10*i))],'scroll':'same'} for i in range(3)])
        self.assertEqual(collect_pages(call,TARGET-timedelta(hours=1),TARGET)[1:],(False,3))
        call=Mock(side_effect=[{'data':[raw(TARGET)],'scroll':'same'},{'data':[raw(TARGET-timedelta(minutes=10))],'scroll':'same'},{'data':[],'scroll':'same'}])
        self.assertEqual(collect_pages(call,TARGET-timedelta(hours=1),TARGET)[1:],(True,3))

    def test_exact_local_parameters_and_stop_on_rate_limit(self):
        def fetch(path,token,args):
            self.assertEqual(token,'fake')
            if path==ACCUM:
                self.assertEqual(args['codibge'],'4201307')
                self.assertEqual(args['data'],'202612021200')
                return []
            self.assertEqual(path,RAW)
            self.assertEqual(args['datainicio'],'202612021100')
            self.assertEqual(args['datafim'],'202612021200')
            raise ProbeError('rate_limited')
        limiter=Mock()
        a=probe([TARGET,TARGET-timedelta(hours=6)],'fake',fetch=fetch,limiter=limiter)
        self.assertEqual(len(a),1)
        self.assertEqual(a[0]['raw_status'],'rate_limited')
        self.assertEqual(limiter.acquire.call_count,2)


if __name__=='__main__':unittest.main()
