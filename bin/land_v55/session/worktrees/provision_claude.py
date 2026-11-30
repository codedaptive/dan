from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def provision_claude(t, launch_dir: Path, memory_dir: Path, quiet=False) -> bool:
    """Give a session folder codeteam's .claude: a .claude/.gitignore of `*` (so git status shows none of it),
    a link per CLAUDE_ENTRIES entry to the codeteam home's claude/ folder, and agent-memory linked to memory_dir
    (made when missing). A worktree whose repo tracks .claude/skills gets the team skills linked by name instead.
    The base checkout (t.repo) keeps its own .claude and gets only the team skills, by name.

    It refuses two folders, creating nothing and returning False (with a warning unless quiet): a launch_dir that
    does not exist, and a jj workspace (.jj) whose .claude is not codeteam's, since jj would snapshot anything
    added there into the workspace's working-copy commit.

    Safe to run again: init, unit (a unit's worktree) and every render (relink_claude) run it, so a session
    folder picks up entries added to the claude home later. True when anything changed (the folder, the
    .gitignore, a link or the memory folder was made or replaced). quiet is the render's pass: it says nothing
    about a kept or refused .claude, nor about a real file left in place.
    """
    d = launch_dir / ".claude"
    changed = False
    # The base checkout keeps its own .claude untouched. A git worktree codeteam
    # made can track files under .claude (PROJECT.md); it still gets the links.
    if launch_dir.resolve() == t.repo.resolve() and d.exists() and not host.ours(d):
        linked, refused = host.link_team_skills(launch_dir, t.home / "claude" / "skills")
        if refused:
            host.warn(f"{d}/skills: team skills not linked, the repo's .claude/.gitignore would show them: {', '.join(refused)}")
        if not quiet:
            host.say_line(f"{launch_dir.name}: its own .claude kept" + (f"; team skills linked: {len(linked)}" if linked else ""))
        return bool(linked)
    reason = host.provision_refusal(launch_dir)
    if reason:
        if not quiet:
            host.warn(reason)
        return False
    if not d.exists():
        d.mkdir()
        changed = True
    # Keep this folder out of `git status` without touching the shared
    # repo's info/exclude, which every other worktree reads.
    gi = d / ".gitignore"
    if not gi.exists():
        gi.write_text("*\n")
        changed = True
    for e in host.CLAUDE_ENTRIES:
        src = t.home / "claude" / e
        if e == "skills" and (d / e).is_dir() and not (d / e).is_symlink():
            linked, refused = host.link_team_skills(launch_dir, src)     # the repo tracks .claude/skills: link by name
            if refused:
                host.warn(f"{d}/skills: team skills not linked, a .gitignore would show them: {', '.join(refused)}")
            changed |= bool(linked)
            continue
        if src.exists():
            changed |= host.link(d / e, src, quiet)
    if not memory_dir.exists():
        memory_dir.mkdir(parents=True)
        changed = True
    changed |= host.link(d / "agent-memory", memory_dir, quiet)
    return changed
