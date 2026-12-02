"""First-publication forecast verification and strict observed matching."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.forecast_verification import summarize, validate_product, STATIONS
from observatorio.multisource import evidence
from observatorio.analysis import iso

NOW = datetime(2026, 11, 11, 0, tzinfo=timezone.utc)


def comparison(now, value=4):
    return {'records':[{'id':'best_match','location_id':'araquari','status':'available',
                       'collected_at':iso(now),'hourly':[{'time':iso(now+timedelta(hours=h)),
                       'precipitation_mm':value,'temperature_c':20} for h in (24,48,72)]}]}


class VerificationTests(unittest.TestCase):
    def test_first_capture_immutable_and_horizon_is_capture_not_run(self):
        a=summarize(comparison(NOW),{},iso(NOW))
        self.assertEqual(len(a['captures']),3)
        self.assertEqual({r['horizon_hours'] for r in a['captures']},{24,48,72})
        self.assertTrue(all(r['model_run_at'] is None for r in a['captures']))
        b=summarize(comparison(NOW,9),{},iso(NOW),previous=a)
        self.assertEqual(a['captures'],b['captures'])
        validate_product(b,iso(NOW),history={})

    def test_no_synthetic_samples_or_future_capture(self):
        self.assertEqual(summarize(comparison(NOW),{},iso(NOW),fixture=True)['captures'],[])
        self.assertEqual(summarize(comparison(NOW+timedelta(minutes=1)),{},iso(NOW))['captures'],[])
        c=comparison(NOW);c['records'][0]['retained_previous']=True
        self.assertEqual(summarize(c,{},iso(NOW))['captures'],[])

    def test_exact_rain_and_temperature_tolerance_missing_not_zero(self):
        a=summarize(comparison(NOW),{},iso(NOW))
        target=NOW+timedelta(hours=24)
        rows=[evidence('cemaden',STATIONS[0],'rain_1h_mm',0,iso(target),hours=1,unit='mm'),
              evidence('cemaden',STATIONS[1],'rain_1h_mm',4,iso(target+timedelta(minutes=1)),hours=1,unit='mm'),
              evidence('cemaden',STATIONS[0],'temperature_c',19,iso(target+timedelta(minutes=5)),unit='°C'),
              evidence('cemaden',STATIONS[1],'temperature_c',20,iso(target+timedelta(minutes=6)),unit='°C')]
        history={'records':rows}
        now=target+timedelta(hours=2)
        b=summarize({},history,iso(now),previous=a)
        groups={(m['variable'],m['station']):m for m in b['metrics'] if m['horizon_hours']==24}
        self.assertEqual(groups['precipitation_mm',STATIONS[0]]['matched'],1)
        self.assertEqual(groups['precipitation_mm',STATIONS[1]]['missing_observation'],1)
        self.assertEqual(groups['temperature_c',STATIONS[0]]['matched'],1)
        self.assertEqual(groups['temperature_c',STATIONS[1]]['matched'],0)
        self.assertIsNone(groups['precipitation_mm',STATIONS[0]]['mae'])
        validate_product(b,iso(now),history=history)
        conflict={'records':rows+[dict(rows[0],value=3)]}
        c=summarize({},conflict,iso(now),previous=b)
        self.assertEqual(next(m for m in c['metrics'] if m['horizon_hours']==24 and m['station']==STATIONS[0] and m['variable']=='precipitation_mm')['matched'],0)

    def test_metrics_with_ten_pairs_and_retention(self):
        prior=None; observations=[]
        for i in range(10):
            t=NOW+timedelta(hours=i*6)
            prior=summarize(comparison(t),{},iso(t),previous=prior)
            observations.append(evidence('cemaden',STATIONS[0],'rain_1h_mm',2,iso(t+timedelta(hours=24)),hours=1,unit='mm'))
        later=NOW+timedelta(hours=80)
        b=summarize({}, {'records':observations},iso(later),previous=prior)
        m=next(m for m in b['metrics'] if m['horizon_hours']==24 and m['station']==STATIONS[0] and m['variable']=='precipitation_mm')
        self.assertEqual((m['matched'],m['mae'],m['bias'],m['rmse']),(10,2,2,2))
        # Retention is measured by target, not capture or evaluation date.
        later_target=max(r['target_at'] for r in b['captures'])
        from observatorio.analysis import moment
        expired=summarize({}, {},iso(moment(later_target)+timedelta(days=7,seconds=1)),previous=b)
        self.assertEqual(expired['captures'],[])

    def test_lost_or_invalid_history_is_explicit(self):
        self.assertEqual(summarize(comparison(NOW),{},iso(NOW),previous_unavailable=True)['recovery_status'],'history_unavailable')
        self.assertEqual(summarize(comparison(NOW),{},iso(NOW),previous={})['recovery_status'],'invalid_previous')


if __name__=='__main__':
    unittest.main()
