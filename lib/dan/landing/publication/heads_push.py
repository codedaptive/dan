from __future__ import annotations

from dan.model.errors import GitError
from dan.ports.git import GitRemotes


def push_heads(git: GitRemotes, repo: str, remote: str, ref: str, commit: str) -> dict:
    """Fast-forward ref on remote to commit and read it back: pushed, mismatch or failed."""
    result = {"outcome": "pushed", "remote": remote, "ref": ref, "commit": commit, "read_back": None}
    try:
        git.push_ref(repo, remote, ref, commit)
    except GitError as error:
        result.update(outcome="failed", error=str(error))
    try:
        result["read_back"] = git.remote_refs(repo, remote, (ref,)).get(ref)
    except GitError as error:
        result["outcome"] = "failed"
        result.setdefault("error", str(error))
        return result
    if result["outcome"] == "pushed" and result["read_back"] != commit:
        result["outcome"] = "mismatch"
    return result
