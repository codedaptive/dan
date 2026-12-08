from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The short reason each kind of item is still open (SPEC v5.5 §11 step 2).
_REASONS = {
    "request": "request folder not joined or withdrawn",
    "squash": "squash out, not published or withdrawn",
    "landing": "landing in flight",
    "set": "landing set open",
    "zone": "zone not at the base's commit",
}


def cmd_drain_check(team, a):
    """`codeteam-land <manifest> drain-check [--json]` (SPEC v5.5 §11 step 2): name each item that still holds the
    team from its quiet point, one line each (with --json, {"open": [item, ...]}). Read only: the jj config is written
    to a folder of its own that is removed after, so the team's land/ folder is never made or changed. Exits 0 when
    nothing is open and GATE (3) when something is."""
    host.require_v55(host.DRAIN_CHECK, team)
    with host.tempfile.TemporaryDirectory() as folder:
        scratch = host.copy.copy(team)
        scratch.dir = host.Path(folder)
        items = host.drain_items(team, host.jj_config(scratch))
    if a.json:
        print(host.json.dumps({"open": items}))
    else:
        for item in items:
            zone = f" (zone {item['zone']})" if item["zone"] else ""
            print(f"{item['kind']} {item['name']}{zone}: {_REASONS[item['kind']]}")
    if items:
        raise SystemExit(host.GATE)
