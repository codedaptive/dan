from pathlib import Path

from dan.ports.landing import LandingPorts

_CHANGE, _ZONE, _REQUEST = "Wuji-Change-Id", "Wuji-Zone", "Wuji-Squash-Request"


def landed_squash(ports: LandingPorts, repo: Path, commit: str) -> dict | None:
    """The landed squash at commit as {change_id, zone, commit (the squash), position (commit)}: commit itself when
    it carries the trailers, else its second parent when commit is that squash's `land <change> (<zone>)` merge;
    None when commit is neither. Includes request when the squash carries Wuji-Squash-Request."""
    parents, message = ports.commit_header(repo, commit)
    own = _trailers(message)
    if own:
        return {**own, "commit": commit, "position": commit}
    if len(parents) < 2:
        return None
    squash = _trailers(ports.commit_header(repo, parents[1])[1])
    if squash and message and message[0].strip().startswith(f"land {squash['change_id']} ("):
        return {**squash, "commit": parents[1], "position": commit}
    return None


def _trailers(message: list[str]) -> dict | None:
    """Read the required change and zone trailers and the optional squash request."""
    found = dict(
        line.strip().split(": ", 1) for line in message
        if line.strip().startswith((f"{_CHANGE}: ", f"{_ZONE}: ", f"{_REQUEST}: "))
    )
    if _CHANGE not in found or _ZONE not in found:
        return None
    squash = {"change_id": found[_CHANGE], "zone": found[_ZONE]}
    if _REQUEST in found:
        squash["request"] = found[_REQUEST]
    return squash
