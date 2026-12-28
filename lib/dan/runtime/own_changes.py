"""The files changed by a request's own commits."""
from __future__ import annotations

from collections.abc import Callable

from dan.model.errors import GitError
from dan.ports.session import RuntimePorts

from .request_commits import request_commits


def own_changes(
    ports: RuntimePorts, show: Callable[..., str | None], tree: str, zone: str, base: str, wo: str
) -> list[str] | None:
    """The files request wo's own commits in tree change, each once, or None after printing why they cannot be read."""
    try:
        entries = ports.git.commit_requests(tree, ("HEAD", "--not", f"refs/heads/zone/{zone}", base))
    except GitError as error:
        print(error, file=ports.stderr())
        return None
    own, untrailered = request_commits(entries, wo)
    if not own and untrailered:
        print(
            f"plan-check {wo}: HEAD has no commit with Wuji-Request: rwt-{wo}; "
            f"commits without it: {' '.join(commit[:12] for commit in untrailered)}",
            file=ports.stderr(),
        )
        return None
    if not own:
        return []
    out = show(tree, "show", "-z", "--name-only", "--no-renames", "--no-relative", "--no-ext-diff", "--format=", *own)
    if out is None:
        return None
    return list(dict.fromkeys(name for name in out.split("\0") if name))
