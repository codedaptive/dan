from __future__ import annotations

import json
from pathlib import Path

from dan.landing.folders.wuji_status import wuji_status
from dan.landing.shared.commands import git
from dan.model.history import JoinResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_took_request(ports: LandingPorts, tree: str, bookmark: str, zone_before: str, tip: str) -> bool:
    """A joined answer stands if the zone moved or already contains the pre-join request tip."""
    after = git(ports, tree, "rev-parse", bookmark).stdout.strip()
    return (
        after != zone_before
        or tip == after
        or git(ports, tree, "merge-base", "--is-ancestor", tip, after, check=False).returncode == 0
    )


def not_joined(
    ports: LandingPorts, result: JoinResult, tree: str, bookmark: str, zone_before: str, tip: str
) -> str | None:
    """Return the reason for an explicit non-join or an unverified join, otherwise None."""
    if result.status == "not-joined":
        return "ccwuji answered not-joined"
    if result.status == "joined" and not zone_took_request(ports, tree, bookmark, zone_before, tip):
        return f"{bookmark} stayed at {zone_before}, which does not contain tip {tip}"
    return None


def join_base(ports: LandingPorts, base: str | None) -> dict:
    return {"base": base} if base else {}


def wuji_base(ports: LandingPorts, tree: Path | str) -> str | None:
    """Return the base from Wuji status or warn once and leave the recorded values unchanged."""
    base, reason = wuji_base_reason(ports, tree)
    if base is None:
        ports.emit(f"{tree}: base not recorded: {reason}", file=ports.stderr())
    return base


def wuji_base_reason(ports: LandingPorts, tree: Path | str) -> tuple[str | None, str | None]:
    try:
        base = wuji_status(ports, tree).get("base")
    except ports.history.JjError as error:
        return None, " ".join(str(error).split()) or "ccwuji status failed"
    if isinstance(base, str) and base.strip():
        return base.strip(), None
    return None, "ccwuji status returned no base"


def open_request(ports: LandingPorts, record: dict, zone: str) -> bool:
    """An unjoined request of this zone with its folder still present."""
    return (
        record.get("zone") == zone
        and "joined" not in record
        and bool(record.get("tree"))
        and ports.files.is_dir(Path(record["tree"]))
    )


def member_word(ports: LandingPorts, team: Team, zone: str, wo: str) -> str:
    path = team.wo_file(wo)
    if ports.files.exists(path) and open_request(ports, json.loads(ports.files.read_text(path)), zone):
        return f"{zone}/{wo}"
    return zone
