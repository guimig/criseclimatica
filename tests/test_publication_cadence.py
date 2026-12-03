import sys
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.analysis import iso
from observatorio.publication_cadence import summarize_cadence,validate_cadence,KEEP_SLOTS

NOW=datetime(2026,12,2,12,4,tzinfo=timezone.utc)


def sample(t,previous=None,**kwargs):
    stamp=iso(t)
    return {'generated_at':stamp,'publication_cadence':summarize_cadence(stamp,previous=previous,**kwargs)}


class CadenceTests(unittest.TestCase):
    def test_burst_missing_slots_and_open_slot_excluded(self):
        first=sample(NOW)
        self.assertEqual(first['publication_cadence']['closed_slots_expected'],0)
        second=sample(NOW+timedelta(minutes=5),first)
        self.assertEqual(len(second['publication_cadence']['observed_slot_ids']),1)
        third=sample(NOW+timedelta(hours=2),second)
        d=third['publication_cadence']
        self.assertEqual((d['closed_slots_expected'],d['closed_slots_observed'],d['closed_slots_without_generation']),(4,1,3))
        self.assertEqual(sample(NOW+timedelta(hours=2),third),third)

    def test_legacy_and_recovery_loss_do_not_invent_outage(self):
        legacy={'generated_at':iso(NOW)}
        d=sample(NOW+timedelta(hours=6),legacy)['publication_cadence']
        self.assertEqual(d['continuity_status'],'initialized')
        self.assertEqual(d['closed_slots_expected'],0)
        d=sample(NOW+timedelta(hours=6),previous_unavailable=True)['publication_cadence']
        self.assertEqual(d['continuity_status'],'restarted_after_unavailable')
        self.assertEqual(d['closed_slots_without_generation'],0)

    def test_rolling_retention_and_reject_modified_count(self):
        first=sample(NOW)
        later=sample(NOW+timedelta(days=31),first)
        d=later['publication_cadence']
        self.assertEqual(d['closed_slots_expected'],KEEP_SLOTS-1)
        self.assertEqual(d['closed_slots_observed'],0)
        self.assertEqual(len(d['observed_slot_ids']),1)
        validate_cadence(d,later['generated_at'])
        d['closed_slots_observed']=100
        with self.assertRaises(ValueError):validate_cadence(d,later['generated_at'])

    def test_fixture_never_establishes_real_slots(self):
        self.assertIsNone(sample(NOW,fixture=True)['publication_cadence'])
        with self.assertRaises(ValueError):validate_cadence(sample(NOW)['publication_cadence'],iso(NOW),fixture=True)


if __name__=='__main__':unittest.main()
