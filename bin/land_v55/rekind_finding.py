"""rekind_finding: change an open finding's kind and route it as if newly filed (spec v5.5 §9 step 7)."""
from __future__ import annotations

import json

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rekind_finding(team: Team, a) -> None:
    """finding-rekind <a.id> --kind K [--severity N] [--zone Z]: set the open finding's kind (and severity and zone
    when given), log the change in its "rekinds" list, take its id out of every fix-forward record that batched it
    under the old kind, then send it on by route_finding as the rekinder. stdout is "<id>: <old> -> <new>". A finding
    not filed on a published change (no change_id: validation, recheck, tool and rule rows) is refused, nothing saved."""
    host.require_v55("finding-rekind", team)
    me = host.os.environ.get("CODETEAM_SESSION") or host.die("set CODETEAM_SESSION to your session name")
    if a.zone and a.zone not in team.zones and a.zone != "orc":
        host.die(f"unknown zone {a.zone}")
    with host.FindingsLock(team):
        row, old = _rekind(team, a, me)
        _unbatch(team, a.id)
    # After the lock: FindingsLock is a non-reentrant flock and the batched routes take it (fix_batch).
    host.route_finding(team, row, me)
    print(f"{a.id}: {old} -> {a.kind}")


def _rekind(team: Team, a, me: str) -> tuple[dict, str]:
    """Under the caller's FindingsLock: rekind open finding a.id in its findings file; return the row and its old
    kind."""
    feature = a.id.rsplit("#", 1)[0]
    items = host.load_findings(team, feature)
    row = next((x for x in items if x["id"] == a.id and x["state"] == "open"), None) or host.die(
        f"no open finding {a.id}")
    if "change_id" not in row:      # route_finding reads change_id and commit; refuse before anything is saved
        host.die(f"{a.id} was not filed on a published change; finding-rekind takes a finding on a published change")
    old = row["kind"]
    row["kind"] = a.kind
    if a.severity is not None:
        row["severity"] = a.severity
    if a.zone:
        row["zone"] = a.zone
    row.setdefault("rekinds", []).append({"from": old, "to": a.kind, "by": me, "time": host.now()})
    host.save_findings(team, feature, items)
    return row, old


def _unbatch(team: Team, fid: str) -> None:
    """Under the caller's FindingsLock: remove fid from the fixes of each fix-forward record holding it, written in
    fix_batch's format."""
    for path in sorted((team.dir / "fix-forward").glob("*.json")):
        record = json.loads(path.read_text())
        if fid in record["fixes"]:
            path.write_text(json.dumps({**record, "fixes": [i for i in record["fixes"] if i != fid]}, indent=2) + "\n")
