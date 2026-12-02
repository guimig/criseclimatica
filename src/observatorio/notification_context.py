"""Exact projection of the validated dashboard for notification consumers.

No new risk calculation, history retention, selection of notices or rule changes.
All evidence in the existing risk and bordering products is copied unchanged.
"""
from __future__ import annotations

from .analysis import moment

KIND = 'araquari_notification_context_not_official_decision'
SOURCE_KIND = 'araquari_weather_dashboard_not_official_decision'
FILE_NAME = 'notification_context.json'
FLAG = 'notification_context_published'
MAX_BYTES = 1_000_000


def project(dashboard):
    stamp = dashboard.get('generated_at')
    if (dashboard.get('schema_version') != 1 or dashboard.get('kind') != SOURCE_KIND
            or dashboard.get('location_id') != 'araquari'
            or dashboard.get('decision_automated') is not False
            or not moment(stamp)
            or dashboard.get('publication_at', stamp) != stamp
            or type(dashboard.get('fixture_mode', False)) is not bool
            or not isinstance(dashboard.get('risk_classification'), dict)
            or dashboard['risk_classification'].get('generated_at') != stamp
            or not isinstance(dashboard.get('bordering_notice_context'), dict)
            or dashboard['bordering_notice_context'].get('checked_at') != stamp):
        raise ValueError('Invalid dashboard for notification context')
    return {'schema_version':1,'kind':KIND,'source_kind':SOURCE_KIND,'location_id':'araquari',
            'generated_at':stamp,'publication_at':stamp,'fixture_mode':dashboard.get('fixture_mode', False),
            'decision_automated':False,
            'risk_classification':dashboard['risk_classification'],
            'bordering_notice_context':dashboard['bordering_notice_context']}


def validate_product(product, dashboard, overview, *, fixture=False):
    if (overview.get(FLAG) is not True or overview.get('publication_at') != dashboard.get('publication_at')
            or overview.get('generated_at') != dashboard.get('generated_at')
            or not isinstance(product,dict) or product.get('fixture_mode') is not fixture
            or product != project(dashboard)):
        raise ValueError('Notification context must exactly match the published dashboard')
