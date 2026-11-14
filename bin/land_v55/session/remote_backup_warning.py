from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def remote_backup_warning(t, repo, name):
    """Warn, for cmd_teardown, when origin still holds a copy of branch name. v5.5 copies a branch to
    refs/backup/<name> (S-23), and a refs/heads copy may still be there, so both are looked for."""
    if not host.land_v55(t):
        if host.git(repo, "ls-remote", "--exit-code", "--heads", "origin", name, check=False).returncode == 0:
            host.warn(f"origin has a backup of {name}; delete it on GitHub when you no longer want it")
        return
    wanted = (f"refs/heads/{name}", f"refs/backup/{name}")
    r = host.git(repo, "ls-remote", "origin", *wanted, check=False)
    if r.returncode != 0:
        return
    # ls-remote's patterns match the tail of a ref, so refs/backup/x/refs/heads/<name> comes back too: keep exact refs.
    listed = {fields[1] for fields in map(str.split, r.stdout.splitlines()) if len(fields) == 2}
    found = [ref for ref in wanted if ref in listed]
    if found:
        host.warn(f"origin has a backup of {name} at {', '.join(found)}; {_delete_hint(name, found)}")


def _delete_hint(name, found):
    # GitHub lists refs/heads copies as branches but not refs/backup ones (S-23), so a backup copy gets the push command.
    push = f"git push origin --delete refs/backup/{name}"
    if found == [f"refs/heads/{name}"]:
        return "delete it on GitHub when you no longer want it"
    if found == [f"refs/backup/{name}"]:
        return f"delete it with: {push}"
    return f"delete refs/heads/{name} on GitHub when you no longer want it, and delete refs/backup/{name} with: {push}"
