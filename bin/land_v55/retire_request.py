from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def retire_request(team: Team, rec: dict, by: str, *, quiet: bool = False) -> None:
    """Keep a removed request folder's record as <wo>.retired.json, naming the command that removed it, and print
    "removed request folder ..." unless quiet (join's output is its own one line).

    A live record always replaces an existing <wo>.retired.json, since it is the request's current state.
    With no live record and a <wo>.retired.json already there, the request was retired before: nothing is
    written, rec is left as it came, and the kept file is named. A live record that vanishes after the
    save is still retired; any other error removing it is raised.
    """
    live = team.wo_file(rec["wo"])
    retired = live.with_suffix(".retired.json")
    # Not atomic: a retire that lands between this check and save_record still writes, and the last
    # writer's retired and removed_by stand.
    if not live.exists() and retired.exists():
        print(f"request folder {rec['wo']} already retired: kept {retired.name}")
        return
    rec["retired"] = host.now()
    rec["removed_by"] = by
    host.save_record(retired, rec)
    live.unlink(missing_ok=True)
    if not quiet:
        print(f"removed request folder {rec['wo']} ({rec['workspace']})")
