from dan.runtime.backup_target import INVALID_MIRROR
from dan.runtime.git import git


def mirror_target(ports, t) -> str:
    remote = getattr(t, "heads_remote", None) or "origin"
    if getattr(t, "local_only", False) or remote == "none":
        return ""
    if ":" in remote or remote.startswith("/"):
        return remote
    if "/" in remote or git(ports, t.repo, "remote", "get-url", remote, check=False).returncode:
        print(INVALID_MIRROR.format(remote), file=ports.stderr())
        return ""
    return remote
