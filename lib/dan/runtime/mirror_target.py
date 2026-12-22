from dan.runtime.git import git


def mirror_target(ports, t) -> str:
    remote = "origin" if t.mirror_remote is None else t.mirror_remote
    if not remote or ":" in remote or "/" in remote:
        return remote
    if git(ports, t.repo, "remote", "get-url", remote, check=False).returncode:
        return ""
    return remote
