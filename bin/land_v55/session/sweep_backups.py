from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def sweep_backups(t, repo) -> dict:
    """{branch: sha} of origin's refs/backup/<branch> copies (S-23; a refs/backup/branches/<b> copy has the key
    branches/<b>, a refs/backup/req/<zone>/rwt-<name> copy the key req/<zone>/rwt-<name>), for
    sweep_landed_branches and drop_request_branches under [land] v55; {} with no git call without v55. A failed read warns and
    returns {}, so the sweep deletes no backup it could not see."""
    if not host.land_v55(t):
        return {}
    r = host.subprocess.run(["git", "-C", repo, "ls-remote", "origin", "refs/backup/*"], capture_output=True, text=True)
    if r.returncode:
        host.warn(f"GitHub backups not read ({host.git_error_line(r)}); none deleted there")
        return {}
    return {ref.replace("refs/backup/", "", 1): sha for sha, ref in (l.split() for l in r.stdout.splitlines() if l)}
