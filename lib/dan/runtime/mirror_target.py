from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.paths.backup_target import INVALID_MIRROR
from dan.runtime.git import git
from dan.runtime.local_heads_remote import local_heads_remote


def mirror_target(ports, t) -> str:
    remote, _ = checkpoint_remote_reason({"heads_remote": getattr(t, "heads_remote", None),
                                          "local_only": getattr(t, "local_only", False)})
    if remote is None or local_heads_remote(remote):
        return ""
    if ":" in remote:
        return remote
    if "/" in remote or git(ports, t.repo, "remote", "get-url", remote, check=False).returncode:
        print(INVALID_MIRROR.format(remote), file=ports.stderr())
        return ""
    return remote
