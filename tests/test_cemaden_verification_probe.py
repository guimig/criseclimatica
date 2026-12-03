import sys
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.cemaden_verification_probe import (probe, summarize, collect_pages, parse_csv, request, ACCUM, RAW, PAGE, CSV, STATIONS, ProbeError)

TARGET=datetime(2026,12,2,12,tzinfo=timezone.utc)
CODE=STATIONS[0]


def raw(t,value=0,code=CODE,quality='0000'):
    return {'codestacao':code,'uf':'SC','id_sensor':10,'datahora':t.strftime('%Y-%m-%d %H:%M'),'valor':value,'qualificacao':quality}


class HistoricalProbeTests(unittest.TestCase):
    def test_historical_probe_is_not_part_of_automatic_publication(self):
        workflow=(Path(__file__).resolve().parents[1]/'.github/workflows/pages.yml').read_text()
        self.assertIn('scripts/audit_publication.py verify',workflow)
        for forbidden in ('guard_cemaden_probe.py','probe_cemaden_verification.py','cemaden-history-probe-a01','probe_marker'):
            self.assertNotIn(forbidden,workflow)
        self.assertNotIn('actions: read',workflow)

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

    def test_legacy_csv_recognizes_only_explicit_columns_and_preserves_missing_quality(self):
        a=parse_csv(('codestacao;datahora;valor\n'+CODE+';2026-12-02 12:00;0,6\n').encode())
        self.assertEqual(a['status'],'csv_response')
        self.assertEqual(a['rows'][0]['valor'],.6)
        tab=parse_csv(('codestacao\tdatahora\tvalor\n'+CODE+'\t2026-12-02 12:00\t0.6\n').encode())
        self.assertEqual(tab['rows'][0]['valor'],.6)
        self.assertIsNone(a['rows'][0]['qualificacao'])
        self.assertEqual(a['scope_from_request'],['uf','id_sensor','codibge'])
        self.assertEqual(parse_csv(b'unknown;rain\nfoo;0\n')['status'],'unrecognized_csv_schema')
        b=parse_csv(('codestacao;datahora;valor;id_sensor\n'+CODE+';2026-12-02 12:00;0;60\n').encode())
        self.assertEqual(b['rows'],[])
        self.assertEqual(b['invalid_rows'],1)
        with self.assertRaises(ProbeError):parse_csv(b'codestacao;codigo;datahora;valor\na;a;2026-12-02 12:00;0\n')

    def test_http_no_content_is_distinct_from_valid_zero(self):
        with patch('observatorio.cemaden_verification_probe.build_opener') as opener:
            response=opener.return_value.open.return_value.__enter__.return_value
            response.status=204
            with self.assertRaisesRegex(ProbeError,'http_204'):request(CSV,'fake',{})
            response.read.assert_not_called()

    def test_csv_probe_uses_exact_documented_legacy_filters(self):
        def fetch(path,token,args):
            if path==ACCUM:
                return [{'codestacao':CODE,'codibge':4201307,'acc1hr':0}]
            self.assertEqual(path,CSV)
            self.assertEqual(args['uf'],'SC')
            self.assertEqual(args['municipio'],'4201307')
            self.assertEqual(args['sensor'],'10')
            return parse_csv(('codestacao;datahora;valor\n'+CODE+';2026-12-02 12:00;0\n').encode())
        limiter=Mock()
        r=probe([TARGET,TARGET-timedelta(hours=6)],'fake',fetch=fetch,limiter=limiter,raw_transport='csv')
        self.assertEqual(len(r),2)
        self.assertEqual(limiter.acquire.call_count,4)
        self.assertEqual(r[0]['raw_status'],'csv_response')
        self.assertFalse(r[0]['stations'][0]['eligible_for_forecast_scores'])
        self.assertIsNone(r[0]['stations'][0]['candidate_sum_mm_not_validated'])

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
