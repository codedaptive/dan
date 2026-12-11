"""off_path_fix_forward: file each G7 failure no squash lies on as a fix-forward, in case 1 of SPEC v5.5 §11 "A G7
failure traced to no squash" (it fails on the base too and the landing publishes), and the placeless failures owed to
orc ("A failure that names no place, beside a send-back"), kept in OWED_FILE until each is filed."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_fix_forward(team: Team, rec: dict, failures: list[str], owe_only: bool = False) -> None:
    """First rec's "g7_placeless" and failures are owed in OWED_FILE against rec's landing (owe_failures), so every
    one is there before any is filed. With owe_only that is all. Then every failure OWED_FILE holds, from this landing
    or an earlier one, is filed against its own landing, in order (g7_fix_forward): at its leading `<path>:<line>`, or
    with where None (to orc) when it names no place; each is removed from the file as soon as it is filed (the file is
    removed once empty). A filing that raises propagates and leaves it and the rest in OWED_FILE, so the next call, on
    any record, files each of them once. Callers hold the landing lock, which covers OWED_FILE."""
    path = team.dir / host.OWED_FILE
    entries = host.json.loads(path.read_text()) if path.exists() else []
    host.owe_failures(team, rec, failures, path, entries)
    if owe_only:
        return
    while entries:
        failure = entries[0]["failures"][0]
        where = host.re.match(r"[^\s:]+:\d+", failure)
        host.g7_fix_forward(team, entries[0]["landing"], where and where.group(0), failure)
        del entries[0]["failures"][0]
        if not entries[0]["failures"]:
            del entries[0]
        if entries:
            host.save_record(path, entries)
        else:
            path.unlink(missing_ok=True)
