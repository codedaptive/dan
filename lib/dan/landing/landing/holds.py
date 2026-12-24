from __future__ import annotations

import datetime as dt
import json

import dan.landing.landing.integration as landing_integration
from dan.landing.folders.guards import jj_failures
from dan.landing.land_files import (
    HOLDS_FILE,
)
from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.model.errors import JjError
from dan.paths.env_name import env_name
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_holds(ports: LandingPorts, team: Team) -> dict:
    """HOLDS_FILE's records, {change_id: {"zone", "by", "at", "because"}}; {} when the file is absent."""
    path = team.dir / HOLDS_FILE
    return json.loads(ports.files.read_text(path)) if ports.files.exists(path) else {}


# The texts resolve_revision's errors carry when the name names no one change (_ccwuji_commit): `change <prefix> names
# 0 squashes at refs/wuji/squash/`, and git rev-parse's `Needed a single revision` for a name that is not a change.
_UNKNOWN = (" names 0 squashes at refs/wuji/squash/", "Needed a single revision")


def unknown_revision(error: Exception) -> bool:
    """True when error's text is one of those unknown-name texts. Any other JjError (a broken config, a git failure
    whose text is none of them) gives False, so it stays a fault. It matches the text because resolve_revision raises
    a plain JjError; a subclass for an unknown name would be shared's change."""
    return any(mark in str(error) for mark in _UNKNOWN)


def hold_target(ports: LandingPorts, team: Team, change: str, *, what: str) -> tuple[str, str]:
    """The (change ID, zone) of the squash change resolves to, recording nothing. what is the caller's label for its
    messages (`land-hold <change>`, `back-out --hold <change>`). The zone is the one whose squash out it is
    (zone_at_commit, which exits 5 when no zone's is). An unknown name (unknown_revision) names neither a queue entry
    nor a squash: `<change> is not queued`, exit 5. Any other library fault goes to jj_failures: `<what>: <error>`,
    exit 1."""
    with jj_failures(ports, what):
        try:
            change_id, commit = ports.history.resolve_revision(team.repo, change)
        except JjError as e:
            if not unknown_revision(e):
                raise
            die(ports, f"{change} is not queued")
        return change_id, landing_integration.zone_at_commit(ports, team, commit, what)


def save_hold(ports: LandingPorts, team: Team, change_id: str, zone: str, because: str) -> None:
    """Record a hold on change_id in HOLDS_FILE: its zone, who held it (CCDAN_SESSION, else "?"), when and why,
    replacing any hold already recorded for it. Prints `<change_id>: held (<because>)`."""
    holds = squash_holds(ports, team)
    holds[change_id] = {
        "zone": zone,
        "by": ports.env.get(env_name("CODETEAM_SESSION"), "?"),
        "at": now(ports),
        "because": because,
    }
    save_record(ports, team.dir / HOLDS_FILE, holds)
    ports.emit(f"{change_id}: held ({because})")


def hold_squash(ports: LandingPorts, team: Team, change: str, because: str) -> None:
    """Record a hold on the squash change resolves to: hold_target finds its change ID and zone (exit 5 on an unknown
    name or one that is no zone's squash out, exit 1 on another library fault), then save_hold records it with who,
    when and why. batch_queue then leaves that zone, and any landing set holding it, out of the batch, and land-change
    refuses the change by name."""
    save_hold(ports, team, *hold_target(ports, team, change, what=f"land-hold {change}"), because)


def release_squash(ports: LandingPorts, team: Team, change: str) -> None:
    """Remove the hold recorded under the change ID change resolves to; exit 2 (`<change> is not held`) when that key
    holds nothing. For an unknown name (unknown_revision) the hold recorded under change itself is removed (an
    abandoned squash's hold can still be released), and with none there change names nothing: `<change> is not
    queued`, exit 5. Any other library fault goes to jj_failures: `land-hold <change>: <error>`, exit 1."""
    holds = squash_holds(ports, team)
    with jj_failures(ports, f"land-hold {change}"):
        try:
            change_id = ports.history.resolve_revision(team.repo, change)[0]
        except JjError as e:
            if not unknown_revision(e):
                raise
            change in holds or die(ports, f"{change} is not queued")
            change_id = change
    holds.pop(change_id, None) or die(ports, f"{change} is not held", 2)
    save_record(ports, team.dir / HOLDS_FILE, holds)
    ports.emit(f"{change_id}: released")


def hold_stamp(iso: str) -> str:
    """iso as "%m-%d %H:%M"."""
    # The record's own UTC offset, as written: no conversion to this machine's zone.
    return dt.datetime.fromisoformat(iso).strftime("%m-%d %H:%M")


def held_squash_rows(ports: LandingPorts, team: Team) -> list[str]:
    """One line per hold in HOLDS_FILE whose zone still has a folder and whose squash out (zone_squash) is still the
    held change, `<change_id>  <zone>  HELD  waits: held by <by> <MM-DD HH:MM>: <because>`, in the file's order; a hold
    whose zone the library cannot answer for is shown anyway. [] for a team not on [land] v55."""
    holds = squash_holds(ports, team)
    if not holds or not team.v55:
        return []
    return [
        f"{change_id}  {hold['zone']}  HELD  waits: held by {hold['by']} {hold_stamp(hold['at'])}: {hold['because']}"
        for change_id, hold in holds.items()
        if _still_out(ports, team, hold["zone"], change_id)
    ]


def _still_out(ports: LandingPorts, team: Team, zone: str, change_id: str) -> bool:
    if not ports.files.is_dir(team.root / "zwt" / zone):
        return False
    try:
        return landing_integration.zone_squash(ports, team, zone) == change_id
    except JjError:
        return True
