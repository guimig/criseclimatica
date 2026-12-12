"""Offline fixtures for read-only Actions inventory and its limitations."""
from datetime import datetime, timezone
import unittest
from unittest.mock import Mock

from scripts import audit_actions_resources as audit

NOW = datetime(2026, 12, 9, 21, tzinfo=timezone.utc)


def artifact(identity, name="dashboard-ux-screenshots", run=1, expired=False, amount=100):
    return {"id": identity, "name": name, "size_in_bytes": amount, "expired": expired,
            "created_at": "2026-12-07T22:00:00Z", "expires_at": "2026-12-10T22:00:00Z",
            "workflow_run": {"id": run, "head_sha": "abc"}}


def run(identity, event="pull_request", conclusion="success", name="Dashboard UX checks"):
    return {"id": identity, "name": name, "workflow_id": 10, "head_sha": "abc",
            "head_branch": "work", "event": event, "conclusion": conclusion,
            "status": "completed", "run_attempt": 1,
            "run_started_at": "2026-12-09T12:00:00Z", "updated_at": "2026-12-09T12:03:00Z"}


class ActionsAuditTests(unittest.TestCase):
    def test_pagination_and_exact_count(self):
        get = Mock(side_effect=[
            {"total_count": 101, "artifacts": [{"id": i} for i in range(100)]},
            {"total_count": 101, "artifacts": [{"id": 100}]},
        ])
        rows, scope = audit.collect(get, "artifacts", "artifacts")
        self.assertEqual(len(rows), 101)
        self.assertTrue(scope["complete"])
        self.assertEqual(get.call_args_list[1].args[1]["page"], 2)

    def test_duplicate_and_changed_total_are_incomplete(self):
        get = Mock(side_effect=[
            {"total_count": 102, "artifacts": [{"id": i} for i in range(100)]},
            {"total_count": 101, "artifacts": [{"id": 99}, {"id": 100}]},
        ])
        rows, scope = audit.collect(get, "artifacts", "artifacts")
        self.assertEqual(len(rows), 101)
        self.assertFalse(scope["complete"])
        self.assertIn("duplicate IDs between pages", scope["warnings"])

    def test_bound_is_not_complete(self):
        get = Mock(return_value={"total_count": 101, "artifacts": [{"id": i} for i in range(100)]})
        _, scope = audit.collect(get, "artifacts", "artifacts", max_pages=1)
        self.assertFalse(scope["complete"])

    def test_expired_and_unknown_metadata(self):
        result = audit.summarize(
            [artifact(1), artifact(2, "dashboard-ux-failure", run=2),
             artifact(3, "github-pages-1", run=3, amount=50),
             artifact(4, run=4), artifact(5, expired=True)],
            [run(1), run(2, conclusion="failure")], NOW,
        )
        self.assertEqual(result["active_artifacts"]["total"], 350)
        self.assertEqual(result["categories_bytes"]["D_legacy_success"]["count"], 1)
        self.assertEqual(result["categories_bytes"]["B_failure"]["count"], 1)
        self.assertEqual(result["categories_bytes"]["review_visual_unknown"]["count"], 1)
        self.assertEqual(result["artifacts_without_sampled_run"], 2)
        self.assertEqual(result["expiring_within_24h"], 0)
        self.assertEqual(result["inventory"][0]["retention_hours"], 72)

    def test_no_false_duplicates_for_weather_runs(self):
        result = audit.summarize([], [run(1), run(2), run(3, "schedule"), run(4, "workflow_dispatch")], NOW)
        self.assertEqual(result["potential_duplicate_pr_run_ids"], [[1, 2]])
        self.assertEqual(result["workflows"]["Dashboard UX checks"]["elapsed_seconds_approx"]["mean"], 180)
        self.assertIsNone(result["active_bytes_per_associated_run"]["mean"])

    def test_no_metadata_is_not_zero_storage(self):
        malformed = artifact(1)
        del malformed["size_in_bytes"]
        with self.assertRaises(audit.AuditError):
            audit.summarize([malformed], [], NOW)

    def test_optional_cache_failure_is_unavailable_not_zero(self):
        get = Mock(side_effect=[
            {"total_count": 0, "artifacts": []},
            {"total_count": 0, "workflow_runs": []},
            audit.AuditError("caches: HTTP 403"),
        ])
        result = audit.audit(get, NOW, 3, include_caches=True)
        self.assertEqual(result["cache_inventory"]["status"], "unavailable")
        self.assertNotIn("bytes", result["cache_inventory"])
        self.assertTrue(result["artifact_scope"]["complete"])

    def test_invalid_repository_is_rejected(self):
        for invalid in ("https://github.com/a/b", "a/..", "a/b?x", "../b"):
            with self.subTest(invalid=invalid), self.assertRaises(audit.AuditError):
                audit.api_reader(invalid)


if __name__ == "__main__":
    unittest.main()
