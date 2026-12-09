"""owe_failures: the G7 failures owed (placeless ones to orc, unowned ones in case 1 against their path) go into
OWED_FILE before anything files them, so a raise never drops one (SPEC v5.5 §11, "A failure that names no place,
beside a send-back")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def owe_failures(team: Team, rec: dict, failures: list[str], path: Path, entries: list[dict]) -> None:
    """Append to entries, OWED_FILE's list (at path), one entry {"landing": rec without "g7_placeless", "failures"}:
    rec's "g7_placeless" (a record saved waiting with the key still carries it) then failures, in that order, less
    duplicates and less any entry already holds, for any landing: a failure a later G7 meets again, or one owed before
    a crash left the key on LANDING_FILE, is owed once. path is saved only when one is owed. Only then is the key
    deleted from rec, and from LANDING_FILE when it holds rec (_waits_as), so a crash between the two leaves them owed
    once, never lost. Callers hold the landing lock, which covers OWED_FILE."""
    owed = [failure for failure in dict.fromkeys([*rec.get("g7_placeless", []), *failures])
            if not any(failure in entry["failures"] for entry in entries)]
    if owed:
        entries.append({"landing": {key: value for key, value in rec.items() if key != "g7_placeless"},
                        "failures": owed})
        host.save_record(path, entries)
    if "g7_placeless" not in rec:
        return
    waiting = team.dir / host.LANDING_FILE
    save = _waits_as(waiting, rec)
    del rec["g7_placeless"]
    if save:
        host.save_record(waiting, rec)


def _waits_as(path: Path, rec: dict) -> bool:
    """Whether path holds rec's landing: its members' change IDs and positions, in order, are rec's. A newer landing
    there, or none, is left as it is."""
    return path.exists() and _key(host.json.loads(path.read_text())) == _key(rec)


def _key(record: dict) -> list[tuple]:
    """A landing's identity: its members' change IDs and positions, in order."""
    return [(member["change_id"], member.get("position")) for member in host.landing_members(record)]
