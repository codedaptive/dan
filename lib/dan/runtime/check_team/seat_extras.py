from pathlib import Path

from dan.ports.files import Files


def seat_extras(
    files: Files, seat: str, cwd: Path, named: dict[str, list[str]], memory: bool,
) -> list[tuple[bool | None, str, str]]:
    rows: list[tuple[bool | None, str, str]] = []
    skills = cwd / ".claude" / "skills"
    if files.is_dir(skills):
        expected = set(named.get("skills", []))
        if memory:
            expected.add("memory")
        for name in sorted(set(files.list_folder(skills)) - expected):
            folder = skills / name
            if files.exists(folder / "SKILL.md"):
                rows.append((False, f"seat {seat}: skill {name} installed, not in catalog.json", str(folder)))
    agents = cwd / ".claude" / "agents"
    if files.is_dir(agents):
        for name in sorted(set(files.list_folder(agents)) - set(named.get("agents", []))):
            if name.endswith(".md"):
                rows.append((False, f"seat {seat}: agent {name} installed, not in catalog.json", str(agents / name)))
    return rows
