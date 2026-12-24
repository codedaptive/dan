from pathlib import Path

from dan.ports.files import Files


def seat_skills(
    files: Files, seat: str, cwd: Path, memory: bool, shipped: list[str],
) -> tuple[list[tuple[bool | None, str, str]], bool]:
    if not files.exists(cwd):
        return [(None, f"seat {seat}: {cwd} not made yet", "")], False
    skills = cwd / ".claude" / "skills"
    if files.is_link(skills) and not files.exists(skills):
        return [(False, f"seat {seat}: .claude/skills is a broken link", files.link_target(skills))], False
    rows: list[tuple[bool | None, str, str]] = []
    for name in shipped:
        folder = skills / name
        if not files.exists(folder / "SKILL.md"):
            rows.append((False, f"seat {seat}: catalog.json names skill {name}, not installed", str(folder)))
    if memory and not files.exists(skills / "memory" / "SKILL.md"):
        rows.append((False, f"seat {seat}: skill memory missing", str(skills / "memory")))
    return rows, True
