from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_repin(t: Team, args):
    """Move the pin branch to the current tip of REF (default: its ref).
    A new ref gets a new folder named for it; `current` follows."""
    team = host.load_team(t, write=True)
    if args.pin not in t.pins:
        host.sys.exit(f"unknown pin '{args.pin}'. Pins: {', '.join(t.pins) or 'none'}")
    x = t.pins[args.pin]
    repo = host.Path(x["repo"]).expanduser()
    rec = team.get("pins", {}).get(args.pin)
    if not rec:
        host.sys.exit("pin not created yet; run init")
    ref = args.ref or rec["ref"]
    if not host.ref_exists(repo, ref):
        host.sys.exit(f"ref {ref} not found in {repo}")
    old = host.Path(rec["path"])
    new = t.pin_path(args.pin, ref)
    if old.exists() and host.is_dirty(old):
        host.sys.exit(f"{old} has local changes; a pin stays read-only")
    if new != old and old.exists():
        host.git(repo, "worktree", "remove", old)
        team["created_worktrees"] = [w for w in team.get("created_worktrees", [])
                                     if (w["path"] if isinstance(w, dict) else w) != str(old)]
    if not new.exists():
        host.ensure_worktree(t, team, new, branch=t.pin_branch(), start=ref, repo=repo)
    if host.head_branch(new) != t.pin_branch():
        host.sys.exit(f"{new} is not on {t.pin_branch()}")
    host.git(new, "reset", "-q", "--hard", ref)
    host.link(t.pin_dir(args.pin) / "current", new)
    team["pins"][args.pin] = {"path": str(new), "ref": ref}
    host.save_json(t.team_file, team)
    print(f"{args.pin}: {new.name} on {t.pin_branch()} at {host.out(new, 'rev-parse', '--short', 'HEAD')} ({ref})")
