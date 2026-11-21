from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def repo_name_of(repo) -> str:
    """The repo's own name: from its origin remote when it has one
    (git@host:org/moot-ee-bench.git -> moot-ee-bench), so renaming the folder a
    clone sits in never renames worktrees. Without a remote: mootx01-ee for
    .repos/mootx01-ee.git, the folder name for a normal clone."""
    url = host.git(repo, "remote", "get-url", "origin", check=False).stdout.strip()
    if url:
        return url.rstrip("/").split("/")[-1].split(":")[-1].removesuffix(".git")
    cd = host.common_dir(repo)
    return cd.parent.name if cd.name == ".git" else cd.name.removesuffix(".git")
