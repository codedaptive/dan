from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _nameless_jin_checks(t):
    """Exit naming the first manifest [[lanes]] entry that carries jin_checks without a `name`: zonetool's reader
    (zone/zone_tool/lane_jin_checks.py) returns a lane's checks with its entry's name, and finds a lane that owns
    nothing by that name alone."""
    for spec in t.m.get("lanes") or []:
        if "jin_checks" in spec and "name" not in spec:
            where = ", ".join(spec.get("owns") or [spec.get("path") or spec.get("glob") or "."])
            host.sys.exit(f"lane entry {where}: an entry with jin_checks needs a `name` in the manifest")


def sync_lanes(t, team):
    """team.json's lanes follow the manifest (problem 2, 2026-11-08: tessera's team.json kept src/ and tests/ after its
    manifest moved to crates/, and the guard, which reads team.json, refused every lane). Every render: each lane
    already in team.json gets the manifest's path, owns, job, test, role, guide and jin_checks (dropped when the
    manifest has none, never written as null); lanes are never added or removed here (init chooses them). Written
    under the team lock, and only when something changed. On a ccjin team it first exits, before writing anything,
    on a manifest [[lanes]] entry that carries jin_checks without a `name`."""
    if host.runs_ccjin(t):   # before the try below, which swallows discover_lanes' exits
        _nameless_jin_checks(t)
    try:
        found = host.discover_lanes(t, t.base)
    except SystemExit:
        return
    keys = ("path", "owns", "job", "test", "role", "guide")
    changed = [n for n, r in team.get("lanes", {}).items()
               if n in found and (any((r.get(k) or None) != (found[n].get(k) or None) for k in keys)
                                  or ("jin_checks" in r, r.get("jin_checks"))
                                  != ("jin_checks" in found[n], found[n].get("jin_checks")))]
    if not changed:
        return
    import fcntl
    with open(t.team_file.with_suffix(".lock"), "a") as lk:
        if host._TEAM_LOCK is None:
            fcntl.flock(lk, fcntl.LOCK_EX)
        disk = host.load_json(t.team_file, None) or team
        for n in changed:
            for lane in (disk["lanes"][n], team["lanes"][n]):
                lane.update({k: found[n].get(k) for k in keys})
                if "jin_checks" in found[n]:
                    lane["jin_checks"] = found[n]["jin_checks"]
                else:
                    lane.pop("jin_checks", None)
        host.save_json(t.team_file, disk)
    host.say_line("lanes: team.json follows the manifest for " + ", ".join(changed))
