import os
from collections.abc import Iterator
from pathlib import Path

from dan.model.is_director import is_director
from dan.ports.files import Files

from .team import Team


def _imports(files: Files, document: Path) -> Iterator[str]:
    if not files.exists(document):
        return
    fenced = False
    for line in files.read_text(document).splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            yield from (token[1:] for token in line.split() if token.startswith("@"))


def director_includes(files: Files, t: Team) -> tuple[list[str], list[str], list[str]]:
    approved, withheld, lines = [], [], []
    rules = Path(os.path.normpath(t.root / "team" / "claude" / "rules"))
    for name, row in t.assistants.items():
        if not is_director(row):
            continue
        folder = t.assistant_cwd(name)
        for path in _imports(files, folder / "CLAUDE.md"):
            if not Path(os.path.normpath(folder / files.expanduser(path))).is_relative_to(rules):
                withheld.append(str(folder))
                lines.append(f"{name}: CLAUDE.md import {path} is outside {rules}; external imports left unapproved")
                break
        else:
            approved.append(str(folder))
    return approved, withheld, lines
