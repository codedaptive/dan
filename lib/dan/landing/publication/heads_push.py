from __future__ import annotations

from dan.landing.shared.timed_out import timed_out
from dan.model.errors import GitError
from dan.ports.git import GitRemotes


def push_heads(git: GitRemotes, repo: str, remote: str, ref: str, commit: str, *,
               timeout: float | None = None) -> dict:
    """Fast-forward ref on remote to commit and read it back: pushed, mismatch, failed, or timeout when either remote
    call passed its deadline."""
    result = {"outcome": "pushed", "remote": remote, "ref": ref, "commit": commit, "read_back": None}
    try:
        git.push_ref(repo, remote, ref, commit, timeout=timeout)
    except GitError as error:
        _record_failure(result, error)
    try:
        result["read_back"] = git.remote_refs(repo, remote, (ref,), timeout=timeout).get(ref)
    except GitError as error:
        _record_failure(result, error)
        return result
    if result["outcome"] == "pushed" and result["read_back"] != commit:
        result["outcome"] = "mismatch"
    return result


def _record_failure(result: dict, error: GitError) -> None:
    """A deadline outranks any other failure and puts its token in the error; otherwise the first error stays."""
    deadline = timed_out(error)
    if deadline:
        result.update(outcome="timeout", error=f"{deadline}: {error}")
        return
    if result["outcome"] != "timeout":
        result["outcome"] = "failed"
    result.setdefault("error", str(error))
