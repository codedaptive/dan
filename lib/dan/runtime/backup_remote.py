from pathlib import Path

from dan.model.text_without_credentials import text_without_credentials
from dan.model.without_credentials import without_credentials
from dan.ports.session import RuntimePorts
from dan.paths.backup_target import backup_target
from dan.runtime.git import git, git_error_line, repo_name_of


def backup_remote(ports: RuntimePorts, t, create: bool = True) -> tuple[str, str]:
    value = getattr(t, 'mirror_remote', 'none') or None
    if value == 'none':
        return '', ''
    if value is None and not create and not ports.files.exists(Path(t.repo)):
        return '', ''
    remotes = _remote_urls(ports, t.repo, value)
    origin_url = remotes.get('origin', '')
    if value is None:
        target, reason = backup_target(None, repo_name_of(ports, t.repo), origin_url, remotes,
                                       ports.proc.capture(['hostname']).stdout.strip())
    else:
        target, reason = backup_target(value, '', origin_url, remotes, '')
    if '/' not in target or ':' in target.partition('/')[0]:
        return target, reason
    if value is not None or ports.files.exists(Path(target)):
        return target, reason
    if not create:
        return '', ''
    result = git(ports, t.repo, 'init', '--bare', '-q', target, check=False)
    if result.returncode:
        return '', (f'Cannot create backup mirror {without_credentials(target)}: '
                    f'{text_without_credentials(git_error_line(result))}')
    return target, reason


def _remote_urls(ports: RuntimePorts, repo, value: str | None) -> dict[str, str]:
    names = ['origin']
    if value not in (None, 'origin') and '/' not in value and ':' not in value:
        names.append(value)
    urls = {}
    for name in names:
        result = git(ports, repo, 'remote', 'get-url', name, check=False)
        if not result.returncode:
            urls[name] = result.stdout.strip()
    return urls
