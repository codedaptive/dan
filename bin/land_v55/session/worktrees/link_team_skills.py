from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def link_team_skills(tree, skills_home):
    """When the repo tracks its own .claude/skills (codegraph's fork: upstream's add-lang and agent-eval), the team's
    skills cannot be one link over the folder: each is linked into it by name, a name already there is left alone,
    and each link is kept out of git by the repo's info/exclude. A link git would still see (a .gitignore of the
    repo's un-ignores it) is removed again, never left to be committed. Returns (linked, refused) names. Never raises
    (2026-11-09: codegraph's sessions and work order trees had none of the team's skills)."""
    linked, refused = [], []
    try:
        d = host.Path(tree) / ".claude" / "skills"
        home = host.Path(skills_home)
        if not d.is_dir() or d.is_symlink() or not home.is_dir():
            return linked, refused
        names = [p.name for p in sorted(home.iterdir()) if p.is_dir() and not p.name.startswith(".")]
        todo = [n for n in names if not (d / n).exists() and not (d / n).is_symlink()]
        if not todo:
            return linked, refused
        gd = host.subprocess.run(["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, timeout=10).stdout.strip()
        if not gd:
            return linked, refused
        ex = host.Path(gd) / "info" / "exclude"
        ex.parent.mkdir(parents=True, exist_ok=True)
        text = ex.read_text() if ex.exists() else ""
        want = [f"/.claude/skills/{n}" for n in names if f"/.claude/skills/{n}\n" not in text]
        if want:
            if host.SKILLS_MARK not in text:
                text = text.rstrip("\n") + ("\n" if text.strip() else "") + host.SKILLS_MARK + "\n"
            ex.write_text(text + "".join(w + "\n" for w in want))
        for n in todo:
            (d / n).symlink_to(home / n)
            r = host.subprocess.run(["git", "-C", str(tree), "check-ignore", "-q", f".claude/skills/{n}"], timeout=10)
            if r.returncode == 0:
                linked.append(n)
            else:
                (d / n).unlink()
                refused.append(n)
    except (OSError, host.subprocess.SubprocessError):
        pass
    return linked, refused
