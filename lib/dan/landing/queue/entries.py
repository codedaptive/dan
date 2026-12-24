import json
from pathlib import Path

from dan.landing.review.findings import all_findings
from dan.landing.shared.commands import now
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.review.batches import entry_priority
from dan.zone.storage import children


def entries(team, *, ports: LandingPorts):
    return sorted(p for p in children(team.dir / "queue", ports=ports) if p.suffix == ".json")


def read_entries(paths, *, ports: LandingPorts) -> dict[Path, dict]:
    """Read one ordered queue snapshot for display or scheduling."""
    return {path: json.loads(ports.files.read_text(path)) for path in paths}


def entry_current(e: dict) -> bool:
    """Check for the fields queue_entry writes after Stage 2 and Stage 3 needs; this checks presence, not values."""
    return all(key in e for key in ("wo", "tip", "base", "zones", "review"))


def entry_path(team, wo, *, ports: LandingPorts):
    for p in entries(team, ports=ports):
        if wo in json.loads(ports.files.read_text(p))["wos"]:
            return p
    return None


def queue_priorities(team, queued: dict[Path, dict], *, ports: LandingPorts) -> dict[Path, int]:
    """Each queued entry's priority (entry_priority, D575), from one read of the findings: land-next's "0-" entries
    get -1, ahead of every class. A work order record that cannot be read, or is not an object, fixes nothing."""
    severity = {f["id"]: f["severity"] for f in all_findings(team, ports=ports)
                if f.get("id") and isinstance(f.get("severity"), int)}
    priorities = {}
    for path, entry in queued.items():
        recs = []
        for w in entry.get("wos") or []:
            try:
                rec = json.loads(ports.files.read_text(team.dir / "wo" / f"{w}.json"))
            except (OSError, ValueError, TypeError):
                continue
            if isinstance(rec, dict):
                recs.append(rec)
        priorities[path] = -1 if path.name.startswith("0-") else entry_priority(recs, severity)
    return priorities


def set_aside_entry(team, p: Path, reason: str, *, ports: LandingPorts) -> bool:
    """Try to move an entry to queue-stale and log a "set aside" row with the reason; return False if the
    filesystem operation fails. The wos are read before the move, since the entry may be unreadable."""
    try:
        wos = json.loads(ports.files.read_text(p))["wos"]
    except (OSError, ValueError, KeyError, TypeError):
        wos = ["(unreadable entry)"]
    try:
        stale = team.dir / "queue-stale"
        ports.files.ensure_folder(stale)
        ports.files.move_atomic(p, stale / p.name)
    except OSError:
        return False
    team.log({"time": now(ports), "wos": wos, "result": "set aside", "reason": reason})
    return True


def prune_entry(team, p: Path, *, ports: LandingPorts) -> list[str]:
    """Prune one entry; return work orders of an unchecked entry only if it was moved aside (set_aside_entry
    logs the reason: an unreadable entry and one naming work orders with no record each get their own)."""
    why = "names work orders with no record"
    try:
        entry = json.loads(ports.files.read_text(p))
        wos = entry["wos"]
        if all(ports.files.exists(team.wo_file(w)) for w in wos):
            if entry_current(entry):
                return []
            if set_aside_entry(team, p, "no current Stage 2 or Stage 3 record; moved to queue-stale", ports=ports):
                return wos
            return []
        if all(ports.files.exists(team.dir / "wo" / f"{w}.landed.json") for w in wos):
            ports.files.remove(p, missing_ok=True)
            return []
    except (OSError, ValueError, KeyError, TypeError):
        wos, why = ["(unreadable entry)"], "cannot be read as a queue entry"
    if set_aside_entry(team, p, f"{why}; moved to queue-stale", ports=ports):
        told = "cannot be read" if wos == ["(unreadable entry)"] else \
            f"named work orders with no record ({', '.join(map(str, wos))})"
        try:
            team.notify(seat_recipient(team.m, "orc"), "NOTE",
                        f"A landing queue entry {told}; it is moved "
                        f"to {team.dir / 'queue-stale' / p.name} and the queue goes on. Queue the work order again with land if it is real.")
        except OSError:
            pass
    return []


def prune_queue(team, *, ports: LandingPorts):
    """Try to remove landed-only entries and set aside entries with missing records or unchecked tips.
    A copy left when land-next renames an entry during landing can otherwise stop queue-run on every pass.
    Try to notify the orchestrator about missing records and send one note for unchecked entries moved aside.
    If an unchecked entry cannot be moved and is the first ready entry (not held, reviewed "land") in queue-run's
    take order (D575), queue-run refuses it on every pass; the queue stops behind it until it is moved, held, or
    corrected."""
    unchecked = []
    for p in entries(team, ports=ports):
        unchecked.extend(prune_entry(team, p, ports=ports))
    if unchecked:
        try:
            team.notify(seat_recipient(team.m, "orc"), "NOTE",
                        f"Work orders {', '.join(map(str, unchecked))} must each run `land` again because Stage 2 or Stage 3 "
                        f"has no current record for their entries. The entries were moved to {team.dir / 'queue-stale'}.")
        except Exception:
            pass
