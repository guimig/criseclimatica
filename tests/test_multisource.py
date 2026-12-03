"""Comparable evidence, outages, equal weights and independent validity."""
import sys
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.multisource import (STATIONS, build, statistics, evidence, merge_history,
    counter_window, local_observations, select_forecast, notices, validate_product, forecast_context,
    validate_history_retention, COUNTER_HISTORY_HOURS, MAX_HISTORY)
from observatorio.unit_inference import annotate
from observatorio.analysis import iso

NOW = datetime(2026, 11, 11, 15, tzinfo=timezone.utc)
STAMP = iso(NOW)


def model(identifier='best_match', missing=None):
    rows = [{'time': iso(NOW+timedelta(hours=i)), 'precipitation_mm': 1,
             'temperature_c': 20, 'wind_kmh': 10, 'gust_kmh': 15} for i in range(49)]
    if missing: rows[3][missing] = None
    return {'id': identifier, 'name': identifier, 'provider': 'Open-Meteo', 'status': 'available',
            'collected_at': STAMP, 'hourly': rows}


def campus():
    return {'status':'available','checked_at':STAMP, 'metrics': {
        'temperature':{'latest':{'time':STAMP,'value':20}},
        'humidity':{'latest':{'time':STAMP,'value':80}},
        'wind_avg':{'latest':{'time':STAMP,'value':10}},
        'wind_gust':{'latest':{'time':STAMP,'value':50}},
        'rain_daily':{'latest':{'time':STAMP,'value':10},'series':[]}}}


class MultisourceTests(unittest.TestCase):
    def test_four_stations_equal_mean_and_extreme_not_diluted(self):
        rows=[evidence('source',s,'rain_1h_mm',v,STAMP,hours=1,unit='mm') for s,v in zip(STATIONS,[0,0,0,80])]
        stat=statistics(rows,'rain_1h_mm',STAMP)
        self.assertEqual(stat['station_count'],4);self.assertEqual(stat['mean'],20)
        self.assertEqual(stat['median'],0);self.assertEqual(stat['maximum'],80)
        self.assertTrue(all(r['weight']==1 for r in stat['members']))

    def test_duplicate_station_is_not_two_votes_and_conflicts_excluded(self):
        r=evidence('cemaden','420130701A','rain_1h_mm',2,STAMP,hours=1,unit='mm')
        self.assertEqual(statistics([r,r],'rain_1h_mm',STAMP)['station_count'],1)
        self.assertEqual(statistics([r,{**r,'value':3}],'rain_1h_mm',STAMP)['station_count'],0)

    def test_unrelated_time_windows_do_not_enter_same_statistic(self):
        rows=[evidence('ifc','ifc-araquari','rain_daily_mm',80,STAMP,unit='mm'),
              evidence('cemaden','420130701A','rain_24h_mm',2,STAMP,hours=24,unit='mm')]
        self.assertEqual(statistics(rows,'rain_24h_mm',STAMP)['mean'],2)
        old={**rows[1], 'end_at':iso(NOW-timedelta(hours=1))}
        self.assertEqual(statistics([rows[1],old],'rain_24h_mm',STAMP)['station_count'],1)

    def test_variable_specific_time_tolerances_and_local_scope(self):
        for field, unit, hours, delta in (
            ('rain_1h_mm', 'mm', 1, 10), ('rain_24h_mm', 'mm', 24, 30),
            ('temperature_c', '°C', 0, 15), ('gust_kmh', 'km/h', 0, 10)):
            rows = [evidence('cemaden', s, field, v, iso(NOW-timedelta(minutes=d)), hours=hours, unit=unit)
                    for s, v, d in zip(STATIONS, [10, 20, 30, 40], [0, delta, delta+1, 0])]
            rows[-1]['scope'] = 'regional_not_araquari_station'
            stat = statistics(rows, field, STAMP)
            self.assertEqual(stat['station_count'], 2)
            self.assertEqual(stat['mean'], 15)
            self.assertEqual(stat['excluded_time_count'], 1)
            self.assertEqual(stat['comparison']['actual_endpoint_difference_minutes'], delta)
            self.assertEqual(stat['comparison']['maximum_endpoint_difference_minutes'], delta)
            self.assertEqual(stat['comparison']['exclusions']['not_local_registered_observation'], 1)
            self.assertEqual(stat['comparison']['representativeness'], 'not_established')

    def test_conflicting_newest_does_not_anchor_or_hide_other_stations(self):
        keys=list(STATIONS)
        latest=evidence('cemaden', keys[0], 'rain_1h_mm', 8, STAMP, hours=1, unit='mm')
        a=evidence('cemaden', keys[1], 'rain_1h_mm', 4, iso(NOW-timedelta(minutes=20)), hours=1, unit='mm')
        b=evidence('cemaden', keys[2], 'rain_1h_mm', 6, iso(NOW-timedelta(minutes=25)), hours=1, unit='mm')
        stat=statistics([latest,{**latest,'value':9},a,b], 'rain_1h_mm', STAMP)
        self.assertEqual(stat['station_count'],2)
        self.assertEqual(stat['mean'],5)
        self.assertEqual(stat['comparison']['exclusions']['conflicting_latest_station_readings'],1)
        self.assertEqual(stat['comparison']['reference_end_at'],a['end_at'])

    def test_invalid_unit_interval_and_future_are_excluded_without_zero(self):
        r=evidence('cemaden', '420130701A', 'rain_1h_mm', 0, STAMP, hours=1, unit='mm')
        invalid=[{**r,'unit':'mm/h'}, {**r,'start_at':STAMP},
                 {**r,'end_at':iso(NOW+timedelta(minutes=1))}]
        stat=statistics(invalid,'rain_1h_mm',STAMP)
        self.assertEqual(stat['status'],'unavailable')
        self.assertEqual(stat['members'],[])
        self.assertEqual(sum(stat['comparison']['exclusions'].values()),3)
        self.assertEqual(statistics([r],'rain_1h_mm',STAMP)['mean'],0)

    def test_approximate_counter_method_keeps_uncertainty_and_equal_weight(self):
        r=evidence('ifc','ifc-araquari','rain_1h_mm',3,STAMP,hours=1,unit='mm',
                   method='counter_difference_5min_approximation',interval_uncertainty_minutes=5,
                   threshold_eligible=False)
        stat=statistics([r],'rain_1h_mm',STAMP)
        self.assertEqual(stat['comparison']['interval_uncertainty_minutes'],5)
        self.assertFalse(stat['members'][0]['threshold_eligible'])
        self.assertEqual(stat['comparison']['instrumental_equivalence'],'not_established')

    def test_failure_or_zero_signature_does_not_erase_other_variables(self):
        c=campus();c['metrics']['temperature']['latest']['value']=0;c['metrics']['humidity']['latest']['value']=0
        rows,rejected=local_observations({},c,{},STAMP)
        self.assertNotIn('temperature_c',[r['variable'] for r in rows]);self.assertIn('gust_kmh',[r['variable'] for r in rows])
        self.assertEqual(sum(r['reason']=='simultaneous_temperature_humidity_zero' for r in rejected),2)
        rows,_=local_observations({}, {}, {}, STAMP);self.assertEqual(rows,[])

    def test_thermo_quality_is_not_inferred_from_freshness(self):
        c=campus()
        rows,_=local_observations({},c,{},STAMP)
        temp=next(r for r in rows if r['variable']=='temperature_c')
        self.assertEqual(temp['instrument_quality'],'unknown')
        self.assertEqual(statistics(rows,'temperature_c',STAMP)['station_count'],0)
        self.assertEqual(statistics(rows,'temperature_c',STAMP)['comparison']['exclusions']['instrument_quality_not_confirmed'],1)
        c['metrics']['temperature']['latest']['instrument_quality']='confirmed'
        rows,_=local_observations({},c,{},STAMP)
        self.assertEqual(statistics(rows,'temperature_c',STAMP)['mean'],20)
        self.assertEqual(statistics(rows,'gust_kmh',STAMP)['mean'],50)
        misleading=evidence('other','ifc-araquari','temperature_c',23,STAMP,unit='°C')
        self.assertEqual(statistics([misleading],'temperature_c',STAMP)['station_count'],0)
        c['metrics']['temperature']['latest']['instrument_quality']='rejected'
        rows,rejected=local_observations({},c,{},STAMP)
        self.assertFalse(any(r['variable']=='temperature_c' for r in rows))
        self.assertTrue(any(r['reason']=='instrument_quality_rejected' for r in rejected))

    def test_partial_model_fallback_by_variable_without_hour_splicing(self):
        f,d=select_forecast({'records':[model(missing='precipitation_mm'),model('ecmwf_ifs025')]},STAMP)
        self.assertEqual(f['rain']['total_mm'],24)
        self.assertEqual(f['sources_by_variable']['precipitation_mm']['id'],'ecmwf_ifs025')
        self.assertEqual(f['sources_by_variable']['gust_kmh']['id'],'best_match')
        self.assertIsNone(f['rain_wind_overlap'])
        self.assertTrue(f['sources_by_variable']['precipitation_mm']['fallback'])
        f,_=select_forecast({'records':[]},STAMP);self.assertEqual(f['status'],'unavailable')

    def test_stale_models_and_conflicting_hour_cannot_be_selected(self):
        r=model();r['collected_at']=iso(NOW-timedelta(hours=9))
        f,_=select_forecast({'records':[r]},STAMP);self.assertEqual(f['status'],'unavailable')
        r=model();r['reference_at']=iso(NOW-timedelta(hours=9))
        f,_=select_forecast({'records':[r]},STAMP);self.assertEqual(f['status'],'unavailable')
        r=model();r['hourly'].append({**r['hourly'][3],'gust_kmh':200})
        f,_=select_forecast({'records':[r]},STAMP)
        self.assertEqual(f['sources_by_variable']['gust_kmh']['status'],'unavailable')
        self.assertEqual(f['sources_by_variable']['temperature_c']['status'],'available')

    def test_counter_difference_not_sum_and_gaps_or_resets_rejected(self):
        rows=[evidence('ifc','ifc-araquari','rain_daily_mm',i/10,iso(NOW-timedelta(minutes=60-5*i)),unit='mm',method='five_minute_counter_max') for i in range(13)]
        r=counter_window(rows,1,STAMP);self.assertAlmostEqual(r['value'],1.2);self.assertFalse(r['threshold_eligible'])
        self.assertIsNone(counter_window(rows[:3]+rows[7:],1,STAMP))
        rows[8]['value']=0;self.assertIsNone(counter_window(rows,1,STAMP))
        self.assertIsNone(counter_window(rows,24,STAMP))

    def test_counter_bins_deduplicate_and_conflicts_remain_excluded(self):
        base=NOW-timedelta(minutes=5)
        readings=[evidence("ifc","ifc-araquari","rain_daily_mm",12,iso(base+timedelta(seconds=s)),unit="mm",method="five_minute_counter_max") for s in (3,19,37)]
        h=merge_history(None,readings,{},STAMP)
        self.assertEqual(len(h["records"]),1)
        self.assertEqual(h["records"][0]["end_at"],iso(base))
        self.assertEqual(merge_history(h,readings,{},STAMP)["records"],h["records"])
        flagged=merge_history(h,[{**readings[-1],"value":13}],{},STAMP)
        self.assertEqual(flagged["records"],[])
        self.assertEqual(len(flagged["conflicts"]),1)
        self.assertEqual(merge_history(flagged,readings,{},STAMP)["records"],[])

    def test_fine_counter_retention_preserves_reported_rows_and_conflict_veto(self):
        def counter(t, value=1):
            return evidence('ifc','ifc-araquari','rain_daily_mm',value,iso(t),unit='mm',method='five_minute_counter_max')
        boundary=NOW-timedelta(hours=COUNTER_HISTORY_HOURS)
        old=counter(boundary-timedelta(minutes=5))
        keep=counter(boundary)
        reported=evidence('ifc','ifc-araquari','rain_daily_mm',3,iso(NOW-timedelta(days=6)),unit='mm')
        cemaden=evidence('cemaden','420130701A','rain_1h_mm',0,iso(NOW-timedelta(days=6)),hours=1,unit='mm')
        old_conflict={'station':'ifc-araquari','variable':'rain_daily_mm','end_at':old['end_at'],'method':'five_minute_counter_max'}
        legacy={'kind':'araquari_normalized_evidence_history','schema_version':1,'records':[old,keep,reported,cemaden],'conflicts':[old_conflict]}
        result=merge_history(legacy,[],{},STAMP)
        self.assertEqual(result['records'],[cemaden,reported,keep])
        self.assertEqual(result['conflicts'],[old_conflict])
        self.assertEqual(result['retention']['fine_daily_counter']['records'],1)
        self.assertEqual(result['retention']['other']['records'],2)
        validate_history_retention(result,STAMP)
        self.assertEqual(merge_history(result,[],{},STAMP),result)
        damaged=deepcopy(result);damaged['records'].append(old)
        with self.assertRaisesRegex(ValueError,'retention window'):validate_history_retention(damaged,STAMP)
        damaged=deepcopy(result);damaged['retention']['all']['records']+=1
        with self.assertRaisesRegex(ValueError,'retention summary'):validate_history_retention(damaged,STAMP)

    def test_fine_counter_pruning_preserves_fresh_window_and_avoids_global_eviction(self):
        def counter(t, value):
            return evidence('ifc','ifc-araquari','rain_daily_mm',value,iso(t),unit='mm',method='five_minute_counter_max')
        fine=[counter(NOW-timedelta(minutes=5*i),0) for i in range(1,2017)]
        # The same fresh one-hour counter difference survives pruning; zero is
        # an observed counter difference, not an inferred missing reading.
        old=counter_window(fine,1,STAMP)
        self.assertIsNotNone(old)
        h=merge_history(None,fine,{},STAMP)
        self.assertEqual(counter_window(h['records'],1,STAMP),old)
        self.assertEqual(h['retention']['fine_daily_counter']['records'],312)
        # Simulate high density of reported station values within seven days.
        # Obsolete counter bins cannot displace old eligible observations.
        others=[evidence('cemaden','420130701A','rain_1h_mm',0,iso(NOW-timedelta(days=6,seconds=i)),hours=1,unit='mm') for i in range(4000)]
        combined=merge_history(None,fine+others,{},STAMP)
        self.assertEqual(combined['retention']['other']['records'],4000)
        self.assertLess(len(combined['records']),MAX_HISTORY)
        self.assertFalse(combined['retention']['at_capacity'])
        validate_history_retention(combined,STAMP)

    def test_full_assessments_are_24h_and_48_samples(self):
        row=evidence("ifc","ifc-araquari","temperature_c",20,STAMP,unit="C")
        h=merge_history(None,[row],{},STAMP)
        h["assessments"]=[{"generated_at":iso(NOW-timedelta(hours=i/4))} for i in range(200)]
        result=merge_history(h,[],{},STAMP)
        self.assertEqual(len(result["assessments"]),48)
        self.assertTrue(all(r["generated_at"]>=iso(NOW-timedelta(hours=24)) for r in result["assessments"]))

    def test_history_repeat_conflicts_and_refusal_of_loss(self):
        row=evidence('ifc','ifc-araquari','temperature_c',20,STAMP,unit='°C')
        h=merge_history(None,[row],{},STAMP);self.assertEqual(h,merge_history(h,[row],{},STAMP))
        h=merge_history(h,[{**row,'value':21}],{},STAMP);self.assertEqual(h['records'],[])
        self.assertEqual(merge_history(h,[row],{},STAMP)['records'],[])
        with self.assertRaises(ValueError):merge_history({},[],{},STAMP)

    def test_inmet_daily_participates_without_hourly_or_quantitative_rain(self):
        feed={'status':'available','retrieved_at':STAMP,'valid_until':iso(NOW+timedelta(hours=6)),
              'days':[{'day':'2026-11-11','minimum_c':18,'maximum_c':25,'periods':[{'period':'tarde','summary':'Chuva','wind_intensity_text':'Fracos'}]}]}
        ctx=forecast_context({},feed,{},STAMP)
        self.assertEqual(ctx['days'][0]['source'],'INMET');self.assertNotIn('precipitation_mm',ctx['days'][0])
        self.assertEqual(forecast_context({},feed,{},iso(NOW+timedelta(hours=7)))['days'],[])

    def test_inmet_and_epagri_notice_weights_equal_and_do_not_set_formal_level(self):
        end=iso(NOW+timedelta(hours=4))
        dash={'assessment':{'base_assessment':{'evidence':[{'status':'eligible','checked_at':STAMP,'valid_from':STAMP,'valid_until':end,'url':'epagri','title':'Temporais'}]}},
              'inmet_context':{'status':'available','retrieved_at':STAMP,'notices':[{'id':'1','type':'Temporal','start_at':STAMP,'end_at':end,'municipalities':[{'location_id':'araquari'}]}]}}
        rows=notices(dash,STAMP);self.assertEqual({r['source']:r['weight'] for r in rows},{'Epagri/Ciram':1,'INMET':1})
        result,h,detail=build(dash,{},campus(),{},{'records':[model()]},{},{},STAMP)
        validate_product(result);self.assertIsNone(result['formal_level'])
        self.assertEqual(len(result['notices']),2)
        self.assertEqual(h['assessments'][0]['notices'], result['notices'])
        _,again,_=build(dash,{},campus(),{},{'records':[model()]},{},{},STAMP,h)
        self.assertEqual(len(again['assessments']),1)
        self.assertEqual(notices(dash,iso(NOW+timedelta(hours=7))),[])

    def test_unit_hypotheses_are_empirical_and_never_silently_confirmed(self):
        feed={'stations':[{'readings':[{'sensor_id':240,'value':0,'unit':None},{'sensor_id':330,'value':35,'unit':None},{'sensor_id':20,'value':15,'unit':None},{'sensor_id':10,'value':1,'unit':'mm'}]}]}
        annotate(feed);a,b,c,d=feed['stations'][0]['readings']
        self.assertEqual(a['unit_inference']['suggested_unit'],'mm/h');self.assertIsNone(a['unit'])
        self.assertEqual(b['unit_inference']['suggested_unit'],'%');self.assertIsNone(c['unit_inference']['suggested_unit'])
        self.assertEqual(d['unit_status'],'documented');self.assertFalse(a['unit_inference']['numeric_analysis_eligible'])

    def test_empty_build_is_partial_not_zero(self):
        data,h,_=build({'assessment':{}},{},{},{},{'records':[]},{},{},STAMP)
        validate_product(data)
        self.assertEqual(data['statistics']['rain_24h_mm']['status'],'unavailable')
        self.assertEqual(data['coverage']['wind']['status'],'unavailable');self.assertEqual(data['signals'],[])


if __name__=='__main__':unittest.main()
