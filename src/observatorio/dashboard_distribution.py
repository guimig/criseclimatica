"""Exact compact first-paint projection, not a second meteorological calculation."""
from __future__ import annotations

from .analysis import moment
from .notification_context import SOURCE_KIND

KIND='araquari_dashboard_summary_not_official_decision'
FILE_NAME='dashboard_summary.json'
FLAG='dashboard_summary_published'
MAX_BYTES=1_000_000

# The essential reader must never interpret these absent series as empty data.
# The legacy full dashboard remains authoritative until the client migration.
TOP_OMIT=frozenset(('forecast_series',))
SYNTHESIS_OMIT=frozenset(('observation_history','campus_history'))


def project(dashboard):
    stamp=dashboard.get('generated_at')
    if (dashboard.get('schema_version')!=1 or dashboard.get('kind')!=SOURCE_KIND
            or dashboard.get('location_id')!='araquari' or dashboard.get('decision_automated') is not False
            or not moment(stamp) or dashboard.get('publication_at',stamp)!=stamp
            or not isinstance(dashboard.get('synthesis'),dict)
            or not isinstance(dashboard['synthesis'].get('observation_history'),list)
            or not isinstance(dashboard['synthesis'].get('campus_history'),dict)
            or not isinstance(dashboard.get('forecast_series'),list)):
        raise ValueError('Invalid dashboard source for first-paint projection')
    result={k:v for k,v in dashboard.items() if k not in TOP_OMIT}
    result.update(kind=KIND,source_kind=SOURCE_KIND,publication_at=stamp,fixture_mode=dashboard.get('fixture_mode',False),
                  distribution={'version':1,'series_included':False,'series_source':'dashboard.json',
                                'omitted_paths':sorted(TOP_OMIT|{'synthesis.'+k for k in SYNTHESIS_OMIT})})
    result['synthesis']={k:v for k,v in dashboard['synthesis'].items() if k not in SYNTHESIS_OMIT}
    return result


def validate_product(summary,dashboard,manifest,*,fixture=False):
    if (not isinstance(summary,dict) or manifest.get(FLAG) is not True
            or manifest.get('publication_at')!=dashboard.get('publication_at')
            or summary.get('fixture_mode') is not fixture or summary!=project(dashboard)):
        raise ValueError('Essential dashboard projection differs from full publication')
