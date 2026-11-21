from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def provision_claude(t, launch_dir: Path, memory_dir: Path, quiet=False) -> bool:
    """LIFTED idea (_provision_claude_dir):

    .claude/ is gitignored, so a fresh worktree checks out NONE of it --
    no settings.json, and critically no hooks/ scripts. A worktree must
    have that tree provided explicitly or every hook referenced by
    settings.json ENOENTs and the write-scope / push gates run as silent
    no-ops.

    Adapted: entries link to the codeteam home, never to the product's
    base checkout. A checkout's own .claude (the base checkout's) is left
    exactly as it is.

    Safe to run again: init, unit (a unit's worktree) and every render (relink_claude) run it, so a session
    folder picks up entries added to the claude home later. True when anything changed (the folder,
    the .gitignore, a link or the memory folder was made or replaced). quiet is the render's pass: it
    says nothing about the base checkout's kept .claude, nor about a real file left in place.
    """
    d = launch_dir / ".claude"
    changed = False
    # Only the base checkout keeps its own .claude untouched. A worktree codeteam
    # made can track files under .claude (PROJECT.md); it still gets the links.
    if launch_dir.resolve() == t.repo.resolve() and d.exists() and not host.ours(d):
        linked, refused = host.link_team_skills(launch_dir, t.home / "claude" / "skills")
        if refused:
            host.warn(f"{d}/skills: team skills not linked, the repo's .claude/.gitignore would show them: {', '.join(refused)}")
        if not quiet:
            host.say_line(f"{launch_dir.name}: its own .claude kept" + (f"; team skills linked: {len(linked)}" if linked else ""))
        return bool(linked)
    if not d.exists():
        d.mkdir(parents=True)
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
