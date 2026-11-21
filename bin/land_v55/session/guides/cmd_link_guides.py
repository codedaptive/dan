from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_link_guides(t: Team, args):
    """In each lane whose guide is AGENTS.md and has no CLAUDE.md, add
    CLAUDE.md -> AGENTS.md and commit it on the lane branch under the lane's
    name. Lanes in auto mode are refused this step as self-modification."""
    team = host.load_team(t)
    for n, r in team["lanes"].items():
        if r.get("ref") or not r["guide"].endswith("AGENTS.md"):
            continue
        wt = host.lane_wt(t, n, r)
        guide = wt / r["guide"]
        link_path = guide.with_name("CLAUDE.md")
        if not guide.exists():
            host.say_line(f"{n}: no guide yet")
            continue
        if link_path.exists() or link_path.is_symlink():
            host.say_line(f"{n}: CLAUDE.md already present")
            continue
        if host.is_dirty(wt):
            host.say_line(f"{n}: worktree has uncommitted changes; skipped")
            continue
        link_path.symlink_to("AGENTS.md")
        env = dict(host._git_env(), GIT_AUTHOR_NAME=host.coord_name(n), GIT_COMMITTER_NAME=host.coord_name(n))
        rel = str(link_path.relative_to(wt))
        host.subprocess.run(["git", "-C", str(wt), "add", rel], env=env, check=True)
        host.subprocess.run(["git", "-C", str(wt), "commit", "-q", "-m",
                        f"docs({n}): CLAUDE.md links to the lane guide"], env=env, check=True)
        host.say_line(f"{n}: CLAUDE.md linked and committed")
