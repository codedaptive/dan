"""The commands a session would be typed that no file it can see defines."""
from pathlib import Path

# Claude Code's own commands: no file to look for.
_BUILT_IN = {"compact", "clear"}


def missing_commands(files, cmds, cwd: Path) -> list[str]:
    """The names of the commands in cmds, built-ins excepted, with neither .claude/commands/<name>.md nor
    .claude/skills/<name>/SKILL.md under cwd or the home folder."""
    roots = (cwd / ".claude", Path(files.expanduser("~", strict=True)) / ".claude")
    names = [c.split()[0].lstrip("/") for c in cmds]
    return [n for n in names if n not in _BUILT_IN and not any(
        files.exists(r / "commands" / f"{n}.md") or files.exists(r / "skills" / n / "SKILL.md") for r in roots)]
