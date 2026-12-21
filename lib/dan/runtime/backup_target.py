from pathlib import Path


def backup_target(mirror_value: str | None, repo_name: str, origin_url: str,
                  remotes: dict[str, str], host: str) -> tuple[str, str]:
    if mirror_value is None:
        path = Path('/Volumes/ColdStorage/backups') / f'{repo_name}-backup.git'
        mirror_value = str(path) if host.split('.')[0].lower() == 'omega' else f'omega:{path}'
    if mirror_value == 'origin':
        return '', 'Backup refused: mirror_remote names origin.'
    if not mirror_value:
        return '', ''
    if '/' in mirror_value or ':' in mirror_value:
        url = mirror_value
    elif mirror_value in remotes:
        url = remotes[mirror_value]
    else:
        return '', ''
    if origin_url and url == origin_url:
        return '', 'Backup refused: the backup mirror has the same URL as origin.'
    return mirror_value, ''
