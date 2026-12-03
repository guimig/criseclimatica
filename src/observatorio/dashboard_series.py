"""Bounded, lossless projection for the current home chart reader.

No additional meteorological calculation, source request, or retained history.
Keep the legacy dashboard unchanged until the browser migration is verified.
"""
from __future__ import annotations

from .dashboard_distribution import project as project_summary
from .notification_context import SOURCE_KIND

KIND = 'araquari_dashboard_chart_series_not_official_decision'
FILE_NAME = 'dashboard_series.json'
FLAG = 'dashboard_series_published'
MAX_BYTES = 2_000_000
CAMPUS_KEYS = ('temperature', 'wind_avg', 'wind_gust', 'rain_1h')
FALLBACK_FIELDS = frozenset(('temperature_c', 'wind_kmh', 'gust_kmh', 'rain_1h_mm', 'rain_24h_mm'))
FALLBACK_KEYS = ('source', 'station', 'variable', 'end_at', 'value', 'instrument_quality', 'method')


def project(dashboard):
    # The producer and summary share the source contract; do not recalculate
    # an endpoint, aggregate, quality flag or forecast interval in transport.
    summary = project_summary(dashboard)
    synthesis = dashboard['synthesis']
    history = synthesis['campus_history']
    series = history.get('series')
    if history.get('version') != 1 or not isinstance(series, dict):
        raise ValueError('Invalid IFC history for chart projection')
    campus = {}
    for key in CAMPUS_KEYS:
        if key in series:
            if not isinstance(series[key], list):
                raise ValueError('Invalid IFC chart series')
            campus[key] = series[key]
    fallback = []
    for row in synthesis['observation_history']:
        if not isinstance(row, dict):
            raise ValueError('Invalid normalized chart observation')
        if row.get('source') == 'ifc' and row.get('variable') in FALLBACK_FIELDS:
            fallback.append({key: row[key] for key in FALLBACK_KEYS if key in row})
    stamp = summary['publication_at']
    return {'schema_version': 1, 'kind': KIND, 'source_kind': SOURCE_KIND,
            'location_id': 'araquari', 'decision_automated': False,
            'generated_at': stamp, 'publication_at': stamp,
            'fixture_mode': summary['fixture_mode'],
            'series_contract': {'version': 1,
                                'observation_history_scope': 'ifc_chart_fallback_only',
                                'external_observation_history': 'observation_history.json',
                                'campus_series_keys': list(CAMPUS_KEYS)},
            'forecast_series': dashboard['forecast_series'],
            'synthesis': {'campus_history': {'version': 1, 'series': campus},
                          'observation_history': fallback}}


def validate_product(product, dashboard, manifest, *, fixture=False):
    if (not isinstance(product, dict) or manifest.get(FLAG) is not True
            or manifest.get('generated_at') != dashboard.get('generated_at')
            or manifest.get('publication_at') != dashboard.get('publication_at')
            or product.get('fixture_mode') is not fixture
            or product != project(dashboard)):
        raise ValueError('Dashboard chart series projection differs from full publication')
