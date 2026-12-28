from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

from dan.landing.shared.remote_timeout import remote_timeout
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_NOT_FORWARD = ("non-fast-forward", "not a fast-forward", "fetch first")


def push_to_remote(ports: LandingPorts, team: Team, zone: str, commit: str, *, to_zone: bool) -> tuple[str, str]:
    """Push commit to [land] zone_remote and return the ref it is on and the SHA read back from it. With to_zone the
    first of the zone's ref and its replay ref on the published base that fast-forwards moves; otherwise, and without
    to_zone, commit goes to a new checkpoint ref. Never forced. An unset remote, a refused push, a remote call past
    its deadline or a read-back that differs raises GitError."""
    remote = team.c("zone_remote", None)
    if not remote:
        raise GitError("[land] zone_remote is not set in the manifest")
    history, repo, timeout = ports.git_history, str(team.repo), remote_timeout(team)
    targets = _zone_refs(ports, team, zone, commit) if to_zone else ()
    ref = next((target for target in targets if _moved_forward(ports, repo, remote, target, commit, timeout)),
               None)
    if ref is None:
        stamp = dt.datetime.fromtimestamp(ports.clock.now(), dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        ref = f"refs/heads/checkpoint/2.x/{zone}/{stamp}-{commit[:12]}"
        history.push_ref(repo, remote, ref, commit, timeout=timeout)
    sha = history.remote_refs(repo, remote, (ref,), timeout=timeout).get(ref)
    if sha != commit:
        raise GitError(f"{ref} on {remote} reads back {sha or 'nothing'}, expected {commit}")
    return ref, sha


def _zone_refs(ports: LandingPorts, team: Team, zone: str, commit: str) -> Iterator[str]:
    """The zone's own ref, then its replay ref on the published base; the base is read only when the first is refused."""
    yield f"refs/heads/zone/2.x/{zone}"
    base = f"refs/heads/{team.m.get('base', 'main')}"
    for published in ports.git_history.merge_bases(str(team.repo), commit, base, first=True):
        yield f"refs/heads/zone-replay/2.x/{zone}/{published}"


def _moved_forward(ports: LandingPorts, repo: str, remote: str, ref: str, commit: str, timeout: float) -> bool:
    """Whether the remote's ref is now at commit; False when moving it there is not a fast-forward."""
    history = ports.git_history
    held = history.remote_refs(repo, remote, (ref,), timeout=timeout).get(ref)
    if held == commit:
        return True
    if held and not (history.verified_commit(repo, held) and history.is_ancestor(repo, held, commit)):
        return False
    try:
        history.push_ref(repo, remote, ref, commit, timeout=timeout)
    except GitError as error:
        if error.timeout is None and any(text in str(error) for text in _NOT_FORWARD):
            return False
        raise
    return True
