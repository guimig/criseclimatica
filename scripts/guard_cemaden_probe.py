"""Reserve the missed A01 historical CSV probe once, after public audit.

Only GitHub Actions metadata is read here. The marker is uploaded before the
provider call; a failed provider call still consumes the one-off attempt.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

ORIGINAL_HEAD = '7937d084401586be495956259e1ea9e8a7fd3090'
MARKER_NAME = 'cemaden-history-probe-a01-20261202-attempt'
PROBE_STEP = 'Inspect exact historical rainfall via official CSV (one-off, informational)'
START = datetime(2026, 12, 2, 17, 12, tzinfo=timezone.utc)
DEADLINE = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)
REPOSITORY = 'guimig/criseclimatica'
LIMIT = 2_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_actions(path, params, token):
    base = 'https://api.github.com/repos/' + REPOSITORY + '/actions/'
    request = Request(base + path + '?' + urlencode(params),
                      headers={'Accept': 'application/vnd.github+json',
                               'Authorization': 'Bearer ' + token,
                               'User-Agent': 'criseclimatica-one-off-guard'})
    with build_opener(NoRedirect()).open(request, timeout=10) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('Actions metadata too large')
    return json.loads(raw)


def collection(payload, field):
    if not isinstance(payload, dict):
        raise ValueError('Invalid Actions metadata')
    rows = payload.get(field)
    count = payload.get('total_count')
    if (not isinstance(rows, list) or type(count) is not int
            or count != len(rows) or any(not isinstance(r, dict) for r in rows)):
        raise ValueError('Incomplete Actions metadata')
    return rows


def decide(now, read):
    if not START <= now < DEADLINE:
        return False, 'outside_one_off_window'
    try:
        markers = collection(read('artifacts', {'name': MARKER_NAME, 'per_page': 100}), 'artifacts')
        if any(r.get('name') != MARKER_NAME for r in markers):
            raise ValueError('Unexpected artifact filter')
        if markers:
            return False, 'attempt_already_reserved'
        # The original push may eventually have been delivered. The old
        # workflow did not create a marker, so inspect its job steps as well.
        prior = collection(read('runs', {'head_sha': ORIGINAL_HEAD, 'event': 'push',
                                         'per_page': 100}), 'workflow_runs')
        for run in prior:
            if run.get('head_sha') != ORIGINAL_HEAD or run.get('event') != 'push':
                raise ValueError('Unexpected run filter')
            if run.get('status') != 'completed':
                return False, 'original_push_not_finished'
            identifier = run.get('id')
            if type(identifier) is not int or identifier <= 0:
                raise ValueError('Invalid workflow identifier')
            jobs = collection(read('runs/' + str(identifier) + '/jobs',
                                   {'filter': 'all', 'per_page': 100}), 'jobs')
            for job in jobs:
                if job.get('name') != 'audit':
                    continue
                steps = job.get('steps')
                if not isinstance(steps, list) or any(not isinstance(s, dict) for s in steps):
                    raise ValueError('Missing audit steps')
                for step in steps:
                    if step.get('name') == PROBE_STEP and step.get('conclusion') != 'skipped':
                        return False, 'original_probe_already_attempted'
        return True, 'no_previous_attempt'
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        # Never request authenticated provider data if the guard is uncertain.
        return False, 'actions_metadata_unverified'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--github-output', type=Path, required=True)
    parser.add_argument('--marker', type=Path, required=True)
    args = parser.parse_args()
    token = os.environ.get('GITHUB_TOKEN', '')
    now = datetime.now(timezone.utc)
    if (not token or os.environ.get('GITHUB_REPOSITORY') != REPOSITORY
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'
            or os.environ.get('GITHUB_RUN_ATTEMPT') != '1'):
        run, reason = False, 'not_first_main_attempt'
    else:
        run, reason = decide(now, lambda p, q: get_actions(p, q, token))
    if run:
        args.marker.write_text(json.dumps({'purpose': MARKER_NAME,
                                           'reserved_at': now.isoformat(),
                                           'run_id': os.environ.get('GITHUB_RUN_ID')}),
                               encoding='utf-8')
    with args.github_output.open('a', encoding='utf-8') as output:
        output.write('run=' + str(run).lower() + '\n')
    print('Cemaden one-off guard: ' + reason)


if __name__ == '__main__':
    main()
