"""off_path_fix_forward: file each G7 failure no squash lies on as a fix-forward, in case 1 of SPEC v5.5 §11 "A G7
failure traced to no squash" (it fails on the base too and the landing publishes), and the placeless failures an
earlier send-back left owed to orc ("A failure that names no place, beside a send-back"), kept in OWED_FILE until
each is filed."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_fix_forward(team: Team, rec: dict, unowned: list[str], owe_only: bool = False) -> None:
    """First the placeless failures rec carries in "g7_placeless", less any unowned holds and any OWED_FILE already
    owes for rec's landing (a crash after OWED_FILE was saved and before LANDING_FILE was), are appended to OWED_FILE
    with rec's landing (without the key); only then is the key deleted from rec, and from LANDING_FILE when it holds
    rec (_waits_as), so a crash between the two leaves them owed once, never lost. With owe_only that is all: nothing
    is filed. Then each of unowned is filed against
    rec, in order (g7_fix_forward): at its leading `<path>:<line>`, or with where None (to orc) when it names no place.
    Last, every failure OWED_FILE holds, from this landing or an earlier one, is filed with where None against its own
    landing, in order, and removed from the file as soon as it is filed (the file is removed once empty). A filing
    that raises propagates and leaves it and the rest in OWED_FILE, so the next call, on any record, files each of
    them once. Callers hold the landing lock, which covers OWED_FILE."""
    path = team.dir / host.OWED_FILE
    entries = host.json.loads(path.read_text()) if path.exists() else []
    _owe(team, rec, unowned, path, entries)
    if owe_only:
        return
    for failure in unowned:
        where = host.re.match(r"[^\s:]+:\d+", failure)
        host.g7_fix_forward(team, rec, where and where.group(0), failure)
    while entries:
        failures = entries[0]["failures"]
        host.g7_fix_forward(team, entries[0]["landing"], None, failures[0])
        del failures[0]
        if not failures:
            del entries[0]
        if entries:
            host.save_record(path, entries)
        else:
            path.unlink(missing_ok=True)


def _owe(team: Team, rec: dict, unowned: list[str], path: Path, entries: list[dict]) -> None:
    """Move rec's "g7_placeless" not in unowned, nor already in an entry for rec's landing (_key), onto entries,
    OWED_FILE's (at path), as one entry, {"landing", "failures"}; the file is saved only when one is owed, and before
    the key leaves rec and LANDING_FILE."""
    if "g7_placeless" not in rec:
        return
    owing = [entry["failures"] for entry in entries if _key(entry["landing"]) == _key(rec)]
    owed = [failure for failure in rec["g7_placeless"]
            if failure not in unowned and not any(failure in failures for failures in owing)]
    if owed:
        entries.append({"landing": {key: value for key, value in rec.items() if key != "g7_placeless"},
                        "failures": owed})
        host.save_record(path, entries)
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
