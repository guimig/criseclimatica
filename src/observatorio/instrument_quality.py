"""Quality of IFC BME observations, separate from age and physical calibration."""
THERMO_METRICS = frozenset(('temperature', 'humidity', 'pressure'))
THERMO_VARIABLES = frozenset(('temperature_c', 'humidity_pct', 'pressure_hpa'))
STATES = frozenset(('confirmed', 'unknown', 'rejected', 'not_assessed'))


def quality(point, key):
    if key not in THERMO_METRICS and key not in THERMO_VARIABLES:
        return 'not_assessed'
    value = (point or {}).get('instrument_quality')
    return value if value in ('confirmed', 'unknown', 'rejected') else 'unknown'


def statistical_eligible(row):
    campus = row.get('source') == 'ifc' or row.get('station') == 'ifc-araquari'
    return (not campus or row.get('variable') not in THERMO_VARIABLES
            or quality(row, row['variable']) == 'confirmed')


def combined_quality(points, key):
    if key not in THERMO_METRICS:
        return 'not_assessed'
    values = {quality(p, key) for p in points}
    return 'rejected' if 'rejected' in values else 'confirmed' if values == {'confirmed'} else 'unknown'
