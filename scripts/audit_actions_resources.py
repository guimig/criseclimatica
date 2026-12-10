"""Read-only GitHub Actions inventory. No uploads, downloads, deletions or billing estimates."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

DEFAULT_REPO = "guimig/criseclimatica"
MAX_RESPONSE_BYTES = 12_000_000
PER_PAGE = 100


class AuditError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_reader(repo, token=None):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or any(
        part in (".", "..") for part in repo.split("/")
    ):
        raise AuditError("Expected owner/repository")
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "actions-resource-audit"}
    if token:
        headers["Authorization"] = "Bearer " + token
    opener = build_opener(NoRedirect())

    def get(endpoint, params):
        if endpoint not in ("artifacts", "runs", "caches"):
            raise AuditError("Unsupported endpoint")
        request = Request(
            f"https://api.github.com/repos/{repo}/actions/{endpoint}?{urlencode(params)}",
            headers=headers, method="GET",
        )
        try:
            with opener.open(request, timeout=20) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise AuditError("API response exceeds audit limit")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise AuditError("Unexpected API response")
            return payload
        except HTTPError as error:
            raise AuditError(f"{endpoint}: HTTP {error.code}") from None
        except (URLError, OSError, ValueError):
            raise AuditError(f"{endpoint}: response unavailable or invalid") from None

    return get


def collect(get, endpoint, key, *, max_pages=10, **filters):
    """Deduplicate by stable ID; report bounds and pagination drift, not a false census."""
    rows, totals, warnings = {}, [], []
    for page in range(1, max_pages + 1):
        payload = get(endpoint, {"per_page": PER_PAGE, "page": page, **filters})
        items = payload.get(key)
        total = payload.get("total_count")
        if not isinstance(items, list) or type(total) is not int or total < 0:
            raise AuditError(f"{endpoint}: invalid pagination metadata")
        totals.append(total)
        for row in items:
            if not isinstance(row, dict) or type(row.get("id")) is not int:
                raise AuditError(f"{endpoint}: missing record identity")
            identity = row["id"]
            if identity in rows and "duplicate IDs between pages" not in warnings:
                warnings.append("duplicate IDs between pages")
            rows[identity] = row
        if len(items) < PER_PAGE or len(rows) >= total:
            break
    if len(set(totals)) != 1:
        warnings.append("API total changed during pagination")
    if len(rows) != totals[-1]:
        warnings.append("returned count differs from API total; inventory incomplete")
    if endpoint == "runs" and filters and len(rows) >= 1000:
        warnings.append("filtered run search reached GitHub's 1000-result ceiling")
    return list(rows.values()), {"reported_total": totals[-1], "pages": page,
                                "unique_records": len(rows), "complete": not warnings,
                                "warnings": warnings}


def stamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except ValueError:
        return None


def seconds(start, end):
    a, b = stamp(start), stamp(end)
    return (b - a).total_seconds() if a and b and b >= a else None


def size(row):
    value = row.get("size_in_bytes")
    if type(value) is not int or value < 0:
        raise AuditError("Missing or invalid size_in_bytes")
    return value


def category(name, run):
    if re.fullmatch(r"github-pages(?:-\d+)?", name):
        return "C_pages_review_history"
    if name == "dashboard-ux-failure":
        return "B_failure"
    if name == "dashboard-ux-screenshots":
        if run and run.get("event") == "pull_request" and run.get("conclusion") == "success":
            return "D_legacy_success"
        if run and (run.get("event") == "workflow_dispatch" or run.get("conclusion") == "failure"):
            return "B_visual_review"
        return "review_visual_unknown"
    return "review_unknown"


def stats(values):
    return {"count": len(values), "total": sum(values),
            "mean": round(sum(values) / len(values), 2) if values else None,
            "max": max(values, default=None)}


def summarize(artifacts, runs, now):
    by_run = {r["id"]: r for r in runs}
    grouped, run_bytes, run_groups, repeats = defaultdict(list), defaultdict(int), defaultdict(list), defaultdict(list)
    inventory = []
    for artifact in artifacts:
        if type(artifact.get("expired")) is not bool:
            raise AuditError("Artifact lacks expiration state")
        if artifact["expired"]:
            continue
        name = artifact.get("name")
        if not isinstance(name, str):
            raise AuditError("Artifact lacks name")
        association = artifact.get("workflow_run") or {}
        identity = association.get("id")
        run = by_run.get(identity)
        category_name = category(name, run)
        amount = size(artifact)
        retention = seconds(artifact.get("created_at"), artifact.get("expires_at"))
        grouped[category_name].append(amount)
        if identity is not None:
            run_bytes[identity] += amount
        expiry = stamp(artifact.get("expires_at"))
        inventory.append({
            "id": artifact["id"], "name": name, "category": category_name,
            "size_bytes": amount, "created_at": artifact.get("created_at"),
            "expires_at": artifact.get("expires_at"), "retention_hours": round(retention / 3600, 3) if retention is not None else None,
            "expires_within_24h": expiry <= now + timedelta(hours=24) if expiry else None,
            "run_id": identity, "head_sha": association.get("head_sha") or (run or {}).get("head_sha"),
            "workflow": (run or {}).get("name"), "event": (run or {}).get("event"),
            "conclusion": (run or {}).get("conclusion"),
        })
    for run in runs:
        run_groups[run.get("name") or "unknown"].append(run)
        # Never equate repeated meteorological collections at the same SHA.
        if run.get("event") == "pull_request" and all(run.get(k) for k in ("workflow_id", "head_sha", "head_branch")):
            repeats[(run["workflow_id"], run["head_sha"], run["head_branch"])].append(run["id"])
    workflows = {}
    for name, group in sorted(run_groups.items()):
        durations = [seconds(r.get("run_started_at"), r.get("updated_at")) for r in group if r.get("status") == "completed"]
        completed = [d for d in durations if d is not None]
        workflows[name] = {
            "runs": len(group), "events": dict(Counter(r.get("event") or "unknown" for r in group)),
            "conclusions": dict(Counter(r.get("conclusion") or "pending" for r in group)),
            "elapsed_seconds_approx": stats(completed),
            "rerun_records": sum((r.get("run_attempt") or 1) > 1 for r in group),
        }
    return {
        "active_artifacts": stats([a["size_bytes"] for a in inventory]),
        "categories_bytes": {name: stats(values) for name, values in sorted(grouped.items())},
        "active_bytes_per_associated_run": stats(list(run_bytes.values())),
        "artifacts_without_sampled_run": sum(a["workflow"] is None for a in inventory),
        "expiring_within_24h": sum(a["expires_within_24h"] is True for a in inventory),
        "unknown_expiration": sum(a["expires_within_24h"] is None for a in inventory),
        "workflows": workflows,
        "potential_duplicate_pr_run_ids": [sorted(ids) for ids in repeats.values() if len(ids) > 1],
        "inventory": sorted(inventory, key=lambda a: (a["expires_at"] or "~", a["id"])),
    }


def audit(get, now, days, include_caches=False):
    start = now - timedelta(days=days)
    period = f"{start.strftime('%Y-%m-%dT%H:%M:%SZ')}..{now.strftime('%Y-%m-%dT%H:%M:%SZ')}"
    artifacts, artifact_scope = collect(get, "artifacts", "artifacts")
    runs, run_scope = collect(get, "runs", "workflow_runs", created=period)
    result = summarize(artifacts, runs, now)
    result.update({"schema_version": 1, "snapshot_at": now.isoformat(),
                   "run_window_start": start.isoformat(), "artifact_scope": artifact_scope,
                   "run_scope": run_scope, "cache_inventory": {"status": "not_requested"}})
    if include_caches:
        try:
            caches, scope = collect(get, "caches", "actions_caches")
            result["cache_inventory"] = {"status": "available", "scope": scope,
                                         "bytes": stats([size(c) for c in caches])}
        except AuditError as error:
            result["cache_inventory"] = {"status": "unavailable", "reason": str(error)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--days", type=int, choices=range(1, 8), default=3)
    parser.add_argument("--include-caches", action="store_true")
    parser.add_argument("--json", action="store_true", help="Include artifact metadata for local comparison")
    args = parser.parse_args()
    try:
        get = api_reader(args.repo, os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))
        result = audit(get, datetime.now(timezone.utc), args.days, args.include_caches)
        result["repository"] = args.repo
    except AuditError as error:
        print(f"Audit unavailable: {error}", file=sys.stderr)
        return 2
    # Compact default. The JSON mode is intended for optional local snapshots,
    # not periodic Actions artifacts. Neither mode reads billing endpoints.
    if not args.json:
        del result["inventory"]
    print(json.dumps(result, indent=2 if args.json else None, ensure_ascii=False, sort_keys=True))
    return 0 if result["artifact_scope"]["complete"] and result["run_scope"]["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
