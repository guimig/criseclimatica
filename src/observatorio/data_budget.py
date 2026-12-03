"""Guard generated JSON against excess growth and irrecoverable publications."""
from pathlib import Path
from .notification_context import FILE_NAME as NOTIFICATION_FILE, MAX_BYTES as NOTIFICATION_MAX_BYTES
from .dashboard_distribution import FILE_NAME as SUMMARY_FILE, MAX_BYTES as SUMMARY_MAX_BYTES
from .dashboard_series import FILE_NAME as SERIES_FILE, MAX_BYTES as SERIES_MAX_BYTES

# The per-file ceilings mirror build_site.fetch_previous_json. Never publish
# state that the next cycle cannot retrieve under its existing safety limit.
DASHBOARD_MAX_BYTES = 5_000_000
RECOVERY_LIMITS = {
    'dashboard.json':DASHBOARD_MAX_BYTES,
    'history.json':3_000_000, 'latest.json':800_000, 'notice_history.json':2_000_000,
    'observation_history.json':3_000_000, 'assessment_history.json':3_000_000,
    'multisource_history.json':16_000_000, 'model_forecast_history.json':5_000_000,
    'forecast_snapshot.json':1_000_000, 'nasa_power.json':100_000,
    'defesa_civil_sc.json':450_000, 'inmet_archive.json':450_000,
    'epagri_geo.json':450_000, 'epagri_notices.json':450_000, 'epagri_bulletins.json':450_000,
    'alerts.json':6_000_000, 'inmet_forecast.json':100_000, 'stations.json':800_000,
    'system_health.json':350_000, 'forecast_verification.json':350_000,
    NOTIFICATION_FILE: NOTIFICATION_MAX_BYTES,
    SUMMARY_FILE: SUMMARY_MAX_BYTES,
    SERIES_FILE: SERIES_MAX_BYTES,
}
MAX_DATA_BYTES = 48_000_000
MAX_JSON_FILES = 150
MAX_OTHER_JSON_BYTES = 16_000_000
WARN_RATIO = .8


def inspect(root: Path):
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Invalid generated data directory')
    sizes = {}
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('Unexpected symbolic link in generated data')
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        if path.suffix != '.json':
            raise ValueError(f'Unexpected non-JSON generated data: {name}')
        size = path.stat().st_size
        limit = RECOVERY_LIMITS.get(name, MAX_OTHER_JSON_BYTES)
        if size > limit:
            raise ValueError(f'Generated data exceeds recovery budget: {name}: {size} > {limit}')
        sizes[name] = size
        if len(sizes) > MAX_JSON_FILES:
            raise ValueError('Generated JSON file count exceeds budget')
    total = sum(sizes.values())
    if total > MAX_DATA_BYTES:
        raise ValueError(f'Generated data exceeds total budget: {total} > {MAX_DATA_BYTES}')
    return {'files':len(sizes), 'total_bytes':total, 'maximum_bytes':MAX_DATA_BYTES,
            'largest':sorted(sizes.items(),key=lambda x:(-x[1],x[0]))[:5],
            'near_limit':sorted(name for name,size in sizes.items()
                                if size >= WARN_RATIO*RECOVERY_LIMITS.get(name,MAX_OTHER_JSON_BYTES))}


def report(root: Path):
    budget = inspect(root)
    top = ', '.join(f'{name}={size}' for name,size in budget['largest'])
    warning = ', '.join(budget['near_limit']) or 'none'
    print(f"Data budget: {budget['files']} JSON; {budget['total_bytes']}/{budget['maximum_bytes']} bytes; largest: {top}; near limit: {warning}")
    return budget
