from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

import dan.landing.landing.failure as landing_failure
import dan.landing.landing.membership as landing_membership
from dan.landing.land_files import (
    LANDING_FILE,
    OWED_FILE,
)
from dan.landing.landing.placement import PLACE
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def off_path_fix_forward(
    ports: LandingPorts, team: Team, rec: dict, failures: list[str], owe_only: bool = False
) -> None:
    """First rec's "g7_placeless" and failures are owed in OWED_FILE against rec's landing (owe_failures), so every
    one is there before any is filed. With owe_only that is all. Then every failure OWED_FILE holds, from this landing
    or an earlier one, is filed against its own landing, in order (g7_fix_forward): at its leading `<path>:<line>`, or
    with where None (to orc) when it names no place; each is removed from the file as soon as it is filed (the file is
    removed once empty). A filing that raises propagates and leaves it and the rest in OWED_FILE, so the next call, on
    any record, files each of them once. Callers hold the landing lock, which covers OWED_FILE."""
    path = team.dir / OWED_FILE
    entries = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else []
    owe_failures(ports, team, rec, failures, path, entries)
    if owe_only:
        return
    while entries:
        failure = entries[0]["failures"][0]
        where = re.match(PLACE, failure)
        landing_failure.g7_fix_forward(ports, team, entries[0]["landing"], where and where.group(0), failure)
        del entries[0]["failures"][0]
        if not entries[0]["failures"]:
            del entries[0]
        if entries:
            save_record(ports, path, entries)
        else:
            ports.files.remove(path, missing_ok=True)


def owe_failures(
    ports: LandingPorts, team: Team, rec: dict, failures: list[str], path: Path, entries: list[dict]
) -> None:
    """Append to entries, OWED_FILE's list (at path), one entry {"landing": rec without "g7_placeless", "failures"}:
    rec's "g7_placeless" (a record saved waiting with the key still carries it) then failures, in that order, less
    duplicates and less any entry already holds, for any landing: a failure a later G7 meets again, or one owed before
    a crash left the key on LANDING_FILE, is owed once. path is saved only when one is owed. Only then is the key
    deleted from rec, and from LANDING_FILE when it holds rec (_waits_as), so a crash between the two leaves them owed
    once, never lost. Callers hold the landing lock, which covers OWED_FILE."""
    owed = [
        failure
        for failure in dict.fromkeys([*rec.get("g7_placeless", []), *failures])
        if not any(failure in entry["failures"] for entry in entries)
    ]
    if owed:
        entries.append(
            {"landing": {key: value for key, value in rec.items() if key != "g7_placeless"}, "failures": owed}
        )
        save_record(ports, path, entries)
    if "g7_placeless" not in rec:
        return
    waiting = team.dir / LANDING_FILE
    save = _waits_as(ports, waiting, rec)
    del rec["g7_placeless"]
    if save:
        save_record(ports, waiting, rec)


def _waits_as(ports: LandingPorts, path: Path, rec: dict) -> bool:
    """Whether path holds rec's landing: its members' change IDs and positions, in order, are rec's. A newer landing
    there, or none, is left as it is."""
    return ports.files.exists(path) and _key(json.loads(ports.files.read_text(path))) == _key(rec)


def _key(record: dict) -> list[tuple]:
    """A landing's identity: its members' change IDs and positions, in order."""
    return [(member["change_id"], member.get("position")) for member in landing_membership.landing_members(record)]


def file_placeless(ports: LandingPorts, team: Team, rec: dict, failures: Iterable[str] = ()) -> None:
    """Owe rec's "g7_placeless" and failures (off_path_fix_forward with owe_only): an owe that raises propagates, as
    nothing is owed then. Then file every owed failure, of any landing (off_path_fix_forward). A filing that raises
    is one stderr line, `placeless G7 failures not filed: <error>`, and it and the rest stay in OWED_FILE for the next
    filing; nothing escapes, so the send-back, hold, publish or refusal around it goes on."""
    off_path_fix_forward(ports, team, rec, list(failures), owe_only=True)
    try:
        off_path_fix_forward(ports, team, rec, [])
    except Exception as e:
        ports.emit(f"placeless G7 failures not filed: {e}", file=ports.stderr())


def close_landing(ports: LandingPorts, team: Team, waiting: dict) -> None:
    """Close the waiting landing as publish does: owe its g7_placeless failures, file them to orc, then remove
    LANDING_FILE. Callers hold the landing lock."""
    off_path_fix_forward(ports, team, waiting, [], owe_only=True)
    file_placeless(ports, team, waiting)
    ports.files.remove(team.dir / LANDING_FILE, missing_ok=True)
