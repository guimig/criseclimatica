"""Cheap schedule check; a missed trigger must not defer the next collection.

Only a valid, fresh, real publication may skip collection. Network failures,
invalid dates and malformed data request collection instead of hiding an outage.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from observatorio.data_budget import DASHBOARD_MAX_BYTES

KIND = 'araquari_weather_dashboard_not_official_decision'


def refresh_needed(data: dict, now: datetime, *, min_age_minutes: int = 25) -> bool:
    if not isinstance(data, dict) or data.get('kind') != KIND or data.get('fixture_mode') or data.get('schema_version') != 1:
        return True
    try:
        generated = datetime.fromisoformat(data['generated_at'].replace('Z', '+00:00'))
        expiry = datetime.fromisoformat(data['valid_until'].replace('Z', '+00:00'))
        if generated.tzinfo is None or expiry.tzinfo is None:
            return True
        age = (now-generated).total_seconds()
        return age < -600 or age >= min_age_minutes*60 or expiry <= now
    except (KeyError, ValueError, TypeError, AttributeError):
        return True


def documentation_only_push(before: str, after: str, *, repo: Path = ROOT) -> bool:
    """Permit a freshness check only after proving a nonempty Markdown-only diff.

    Missing history (including a shallow checkout), an unexpected HEAD, a
    rename out of production, or a Git error must not suppress collection.
    No network fetch or shell is used.
    """
    if not all(re.fullmatch(r'[0-9a-f]{40}', value or '') for value in (before, after)):
        return False
    if before == after or before == '0'*40 or after == '0'*40:
        return False
    try:
        head = subprocess.check_output(['git', 'rev-parse', '--verify', 'HEAD'],
                                       cwd=repo, stderr=subprocess.DEVNULL, timeout=5)
        if head.strip() != after.encode('ascii'):
            return False
        changed = subprocess.check_output(
            ['git', 'diff', '--no-ext-diff', '--no-renames', '--name-only',
             '-z', before, after, '--'],
            cwd=repo, stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    if not changed or not changed.endswith(b'\0'):
        return False
    paths = changed[:-1].split(b'\0')
    return all(path.startswith(b'docs/') and path.endswith(b'.md') for path in paths)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--force', choices=('true', 'false'), default='false')
    parser.add_argument('--github-output', type=Path, required=True)
    parser.add_argument('--push-before', default='')
    parser.add_argument('--push-after', default='')
    args = parser.parse_args()
    refresh = True
    reason = 'forced collection'
    force = args.force == 'true'
    if force and args.push_before and args.push_after and documentation_only_push(args.push_before, args.push_after):
        force = False
        print('Documentation-only push verified; check publication freshness.')
    if not force:
        try:
            checked_at = datetime.now(timezone.utc)
            request = Request('https://guimig.github.io/criseclimatica/data/dashboard.json?check_at='+str(int(checked_at.timestamp())),
                              headers={'Cache-Control': 'no-cache', 'User-Agent': 'criseclimatica-refresh-check'})
            with urlopen(request, timeout=15) as response:
                raw = response.read(DASHBOARD_MAX_BYTES+1)
            if len(raw) > DASHBOARD_MAX_BYTES:
                raise ValueError('Oversized dashboard')
            refresh = refresh_needed(json.loads(raw), datetime.now(timezone.utc))
            reason = 'publication requires collection' if refresh else 'publication is less than 25 minutes old'
        except (OSError, ValueError, TypeError):
            reason = 'publication could not be verified; collect rather than skip'
    with args.github_output.open('a', encoding='utf-8') as output:
        output.write(f'refresh={str(refresh).lower()}\n')
    print(f'Refresh check: {str(refresh).lower()} ({reason})')


if __name__ == '__main__':
    main()
