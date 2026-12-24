from pathlib import Path
from urllib.parse import urlsplit

INVALID_MIRROR = 'Mirror refused: {!r} is not a configured remote; give an absolute path or a URL.'


def backup_target(mirror_value: str | None, repo_name: str, origin_url: str,
                  remotes: dict[str, str], host: str) -> tuple[str, str]:
    if not mirror_value:
        path = Path('/Volumes/ColdStorage/backups') / f'{repo_name}-backup.git'
        mirror_value = str(path) if host.split('.')[0].lower() == 'omega' else f'omega:{path}'
    if mirror_value == 'origin':
        return '', 'Backup refused: mirror_remote names origin.'
    if mirror_value == 'none':
        return '', ''
    if mirror_value.startswith('/') or ':' in mirror_value:
        url = mirror_value
    elif mirror_value in remotes:
        url = remotes[mirror_value]
    else:
        return '', INVALID_MIRROR.format(mirror_value)
    if origin_url and _repo_key(url) == _repo_key(origin_url):
        return '', 'Backup refused: the backup mirror has the same URL as origin.'
    return mirror_value, ''


def _repo_key(url: str) -> str:
    if '://' in url:
        parts = urlsplit(url)
        host = parts.hostname or ''
        path = parts.path.removeprefix('/')
    else:
        host, separator, path = url.partition(':')
        if not separator or '/' in host or path.startswith('/'):
            return 'path:' + url.rstrip('/')
        host = host.rpartition('@')[2]
    return f"repo:{host.lower()}/{path.lower().rstrip('/').removesuffix('.git')}"
