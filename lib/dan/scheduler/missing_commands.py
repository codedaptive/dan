"""The commands a session would be typed that no file it can see defines."""
from pathlib import Path

_BUILT_IN = {"compact", "clear"}


def missing_commands(files, cmds, roots: tuple[Path, ...]) -> list[str]:
    """The names of the commands in cmds, built-ins excepted, with neither <root>/commands/<name>.md nor
    <root>/skills/<name>/SKILL.md under any of roots."""
    names = [c.split()[0].lstrip("/") for c in cmds]
    return [n for n in names if n not in _BUILT_IN and not any(
        files.exists(r / "commands" / f"{n}.md") or files.exists(r / "skills" / n / "SKILL.md") for r in roots)]
