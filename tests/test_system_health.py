"""Operational health regressions and identity of published risk."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from observatorio.system_health import SOURCE_IDS, summarize, validate_product
from build_site import build
from validate_site import validate

STAMP = "2026-12-02T14:00:00Z"
NEXT = "2026-12-02T14:30:00Z"
OLD = "2026-12-02T13:00:00Z"

def sample(stamp=STAMP, previous=None, fixture=False, status="available", **kwargs):
    feeds = {key: {"status": status, "checked_at": stamp} for key in SOURCE_IDS
             if key not in ("open_meteo", "ecmwf", "gfs", "campus_ifc")}
    feeds["inmet_catalog"]["catalog_status"] = "cached"
    feeds["epagri_geo"].update(status="cached", retrieved_at=OLD)
    feeds["inmet_notices"].update(status="no_recent_notices", retrieved_at=stamp)
    feeds["defesa_sc"].update(status="unavailable", last_attempt_at=OLD,
        attempt_state="retry_deferred", next_attempt_at="2026-12-02T16:00:00Z")
    feeds["inmet_archive"].update(status="stale", latest_observation_at=OLD,
        archive_fetch_state="retry_deferred", last_download_outcome="download_failed")
    classification = {"level": None, "method_version": "v4", "basis": "insufficient_current_evidence",
                      "valid_until": None, "requirements": [
                          {"id": "rain_24h_mm", "available": False},
                          {"id": "warnings", "available": True, "valid_until": "2026-12-02T16:00:00Z"}]}
    return summarize({"available_locations": 1, "total_locations": 2},
                     {"araquari": {"collected_at": stamp, "current": {"time": OLD}}},
                     feeds, {"records": []},
                     {"status": "available", "checked_at": stamp, "metrics": {},
                      "context": {"rain_reconstruction": {"windows": [{"hours": 24, "validated_minutes": 20}]}}},
                     classification, stamp, previous=previous, fixture=fixture, **kwargs)

class SystemHealthTests(unittest.TestCase):
    def test_source_semantics_and_missing_requirement(self):
        data = sample()
        rows = {r["id"]: r for r in data["sources"]}
        self.assertEqual(rows["open_meteo"]["status"], "partial")
        self.assertEqual(rows["campus_ifc"]["coverage"]["available"], 20)
        self.assertEqual(rows["epagri_geo"]["last_successful_check_at"], OLD)
        self.assertEqual(rows["defesa_sc"]["reported_attempt_at"], OLD)
        self.assertEqual(rows["defesa_sc"]["attempt_state"], "retry_deferred")
        self.assertEqual(rows["defesa_sc"]["next_attempt_at"], "2026-12-02T16:00:00Z")
        self.assertEqual(rows["inmet_archive"]["reference_kind"], "delayed_regional_observation")
        self.assertEqual(rows["inmet_archive"]["last_download_outcome"], "download_failed")
        self.assertIsNone(rows["defesa_sc"]["last_successful_check_at"])
        self.assertEqual(data["risk"]["missing_requirements"], ["rain_24h_mm"])
        self.assertEqual(data["daily"][0]["publications"], 1)
        self.assertIsNone(data["risk"]["level"])

    def test_daily_counts_repeated_publication_and_failures(self):
        first = sample()
        second = sample(NEXT, first, status="unavailable")
        third = sample(NEXT, second, status="unavailable")
        self.assertEqual(second, third)
        self.assertEqual(third["daily"][0]["publications"], 2)
        self.assertEqual(third["daily"][0]["sources"]["defesa_sc"], {"unavailable": 2})
        rows = {r["id"]: r for r in third["sources"]}
        self.assertEqual(rows["defesa_sc"]["consecutive_failed_publications"], 2)
        self.assertEqual(rows["cemaden_rain"]["last_successful_check_at"], STAMP)

    def test_invalid_prior_and_fixture_never_count_as_live_success(self):
        self.assertEqual(sample(previous={"invalid": True})["history_status"], "previous_unavailable")
        self.assertEqual(sample(previous_unavailable=True)["history_status"], "previous_unavailable")
        synthetic = sample(fixture=True)
        self.assertFalse(synthetic["daily"])
        self.assertTrue(all(r["status"] == "fixture_mode" and not r["last_successful_check_at"] for r in synthetic["sources"]))

    def test_reject_fabricated_coverage_and_counts(self):
        data = sample()
        data["sources"][0]["coverage"]["available"] = 9
        with self.assertRaisesRegex(ValueError, "coverage"):
            validate_product(data, STAMP)
        data = sample()
        data["daily"][0]["publications"] += 1
        with self.assertRaisesRegex(ValueError, "daily counts"):
            validate_product(data, STAMP)

    def test_artifact_validates_and_rejects_mismatched_classification(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "site"
            build(target, fixture=ROOT / "tests/fixtures/open_meteo.json")
            path = target / "data/system_health.json"
            health = json.loads(path.read_text())
            self.assertTrue(health["fixture_mode"])
            validate(target, fixture=True)
            health["risk"]["level"] = "vermelho"
            path.write_text(json.dumps(health))
            with self.assertRaisesRegex(ValueError, "risk differs"):
                validate(target, fixture=True)
