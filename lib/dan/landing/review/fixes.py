from __future__ import annotations

import json
import re
from pathlib import Path

from dan.landing.land_files import (
    FIXES_FILE,
)
from dan.landing.queue.followups import load_slow_tests, slow_tests_path
from dan.landing.review.findings import FindingsLock, find_finding
from dan.landing.shared.commands import die
from dan.landing.shared.records import save_record
from dan.model.errors import JjError
from dan.ports.files import Files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def read_fixes(files: Files, path: Path) -> dict[str, list[str]]:
    """Only an empty file means an empty record. A read or parse failure must stop the update."""
    return json.loads(files.read_text(path) or "{}")


def commit_fix_ids(record: dict[str, list[str]]) -> set[str]:
    """IDs with a per-commit record, as distinct from older change-only fixes."""
    return {fid for key, ids in record.items() if key.startswith("commit/") for fid in ids}


def commit_only_changes(ports: LandingPorts, team: Team, record: dict[str, list[str]]) -> dict[str, str]:
    """Recover missing change keys from the squash trailers, outside the findings lock.
    A withdrawn squash's IDs still belong to its zone until the next squash takes them."""
    indexed = {fid for key, ids in record.items() if not key.startswith("commit/") for fid in ids}
    changes = {}
    for key, ids in record.items():
        if not key.startswith("commit/") or indexed.issuperset(ids):
            continue
        try:
            change, _ = ports.history.current_commit(team.repo, key.removeprefix("commit/"))
        except (JjError, ValueError):
            continue
        changes[key] = change
    return changes


def record_fixes(ports: LandingPorts, team: Team, change_id: str, fixes: list[str], zone: str, commit: str) -> None:
    """Record under a squash's change ID in FIXES_FILE what it fixes: first the IDs held under "zone/<zone>" (carried
    there by drop_fixes from a withdrawn squash whose work stays on the zone), then the findings and slow#N follow-ups
    of its --fixes, in order and once each; the held key is removed. publish_landing closes them (close_fixes). A
    rework keeps the change ID (S-2), so a reworked squash keeps its list. The
    file is read and written under FindingsLock: squash calls this after its ZIT lock is released, so another zone's
    squash (record_fixes), a withdraw (drop_fixes) or a publish (close_fixes) may update the file at the same time.
    No fixes and no file: nothing can be held, so it returns before the lock (whose constructor makes the findings
    folder)."""
    path = team.dir / FIXES_FILE
    if not fixes and not is_file(path, ports=ports):
        return
    with FindingsLock(team, ports=ports):
        record = read_fixes(ports.files, path) if is_file(path, ports=ports) else {}
        held = record.pop(f"zone/{zone}", [])
        if not held and not fixes and change_id not in record:
            return
        named = record.setdefault(change_id, [])
        named += [fid for fid in dict.fromkeys(held + fixes) if fid not in named]
        adds = set(held + fixes)
        kept = commit_fix_ids(record)
        record[f"commit/{commit}"] = [fid for fid in named if fid in adds or fid in kept]
        save_record(ports, path, record)


def carry_fixes(ports: LandingPorts, team: Team, old: str | None, new: str | None) -> None:
    if not old or not new or old == new:
        return
    path = team.dir / FIXES_FILE
    source = f"commit/{old}"
    if not is_file(path, ports=ports) or source not in read_fixes(ports.files, path):
        return
    with FindingsLock(team, ports=ports):
        record = read_fixes(ports.files, path)
        if source in record:
            record[f"commit/{new}"] = record[source].copy()
            save_record(ports, path, record)


def drop_fixes(ports: LandingPorts, team: Team, change_id: str, zone: str) -> None:
    """At the withdraw of change_id: carry its FIXES_FILE entry to the key "zone/<zone>", after any IDs already held
    there, once each. The withdrawn work stays on the zone, so the zone's next squash still fixes what it named:
    record_fixes moves the held IDs onto that squash's change ID, whose publish closes them (close_fixes). The held key
    is never closed by itself: publish_landing's leftover pass reads only keys a PUBLISHED_FILE row names. No file or
    no entry: no write. The file is read and written under FindingsLock: a squash's record_fixes and a publish's
    close_fixes write the same file."""
    path = team.dir / FIXES_FILE
    if not is_file(path, ports=ports):
        return
    with FindingsLock(team, ports=ports):
        record = read_fixes(ports.files, path)
        if change_id not in record:
            return
        held = record.setdefault(f"zone/{zone}", [])
        held += [fid for fid in dict.fromkeys(record.pop(change_id)) if fid not in held]
        save_record(ports, path, record)


def check_fix_ids(ports: LandingPorts, team: Team, fixes: list[str] | None) -> None:
    """Die (exit 5, REFUSED) at the first id in fixes, in order, that is not open: a slow#N id must be an open entry of
    the slow-tests follow-ups (closed at Stage 4, never a finding), any other id an open finding. No ids: nothing is
    read."""
    for fid in fixes or []:
        if re.fullmatch(r"slow#\d+", fid):
            if not any(x.get("id") == fid and x.get("state") == "open" for x in load_slow_tests(team, ports=ports)):
                die(ports, f"--fixes {fid}: no open slow-tests follow-up {fid} ({slow_tests_path(team)})")
            continue
        finding = find_finding(team, fid, ports=ports)
        if not finding or finding.get("state") != "open":
            die(ports, f"--fixes {fid}: no open finding {fid} (codeteam-land {team.manifest} findings --open)")
