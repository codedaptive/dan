from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sync_lanes(t, team):
    """team.json's lanes follow the manifest (problem 2, 2026-11-08: tessera's team.json kept src/ and tests/ after its
    manifest moved to crates/, and the guard, which reads team.json, refused every lane). Every render: each lane
    already in team.json gets the manifest's path, owns, job, test, role and guide; lanes are never added or removed
    here (init chooses them). Written under the team lock, and only when something changed."""
    try:
        found = host.discover_lanes(t, t.base)
    except SystemExit:
        return
    keys = ("path", "owns", "job", "test", "role", "guide")
    changed = [n for n, r in team.get("lanes", {}).items()
               if n in found and any((r.get(k) or None) != (found[n].get(k) or None) for k in keys)]
    if not changed:
        return
    import fcntl
    with open(t.team_file.with_suffix(".lock"), "a") as lk:
        if host._TEAM_LOCK is None:
            fcntl.flock(lk, fcntl.LOCK_EX)
        disk = host.load_json(t.team_file, None) or team
        for n in changed:
            for k in keys:
                disk["lanes"][n][k] = found[n].get(k)
                team["lanes"][n][k] = found[n].get(k)
        host.save_json(t.team_file, disk)
    host.say_line("lanes: team.json follows the manifest for " + ", ".join(changed))
