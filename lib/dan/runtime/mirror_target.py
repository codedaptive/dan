from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.paths.backup_target import INVALID_MIRROR
from dan.runtime.git import git


def mirror_target(ports, t) -> str:
    remote, _ = checkpoint_remote_reason({"heads_remote": getattr(t, "heads_remote", None),
                                          "local_only": getattr(t, "local_only", False)})
    if remote is None:
        return ""
    if ":" in remote or remote.startswith("/"):
        return remote
    if "/" in remote or git(ports, t.repo, "remote", "get-url", remote, check=False).returncode:
        print(INVALID_MIRROR.format(remote), file=ports.stderr())
        return ""
    return remote
