from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_discard(t: Team, args):
    """Undo the last integrate: integration goes back to where it was."""
    team = host.load_team(t, write=True)
    iw = host.tier_worktree(t, "integration")
    last = team.get("last_integrate") or {}
    if not last:
        host.sys.exit("nothing to discard")
    if host.out(iw, "rev-parse", "HEAD") != last["commit"]:
        host.sys.exit(f"{t.integration} has moved since the last integrate; nothing was changed")
    host.require_clean(iw)
    host.git(iw, "reset", "-q", "--hard", last["before"])
    for x in last["features"]:
        rec = team["features"][x]
        took = set(last.get("taken", {}).get(x, rec["exchange"]))
        if rec["state"] == t.integration:
            # Completed by this integrate: what earlier sets took stays taken.
            rec["state"] = "lanes"
            earlier = [c for c in rec["exchange"] if c not in took]
            if earlier:
                rec["integrated"] = earlier
        else:
            rec["integrated"] = [c for c in rec.get("integrated", []) if c not in took]
            if not rec["integrated"]:
                rec.pop("integrated", None)
    team["last_integrate"] = {}
    host.save_json(t.team_file, team)
    host.backup(t, t.integration)
    host.post(t, t.general, t.builder or t.orc_name(), "NOTE", host.tier_recipient(t),
         f"{t.integration} discarded {last['commit'][:10]} (features {', '.join(last['features'])})")
    print(f"{t.integration} back at {last['before'][:10]}")
