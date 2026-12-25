import re
from collections.abc import Iterator
from pathlib import Path

from dan.model.is_director import is_director
from dan.ports.files import Files

from .team import Team

_FENCE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,})")


def _imports(files: Files, document: Path) -> Iterator[str]:
    if not files.exists(document):
        return
    fence = ""
    for line in files.read_text(document).splitlines():
        run = _FENCE.match(line)
        if fence:
            if run and run[1].startswith(fence) and not line[run.end():].strip():
                fence = ""
        elif run:
            fence = run[1]
        else:
            yield from (token[1:] for token in line.split() if token.startswith("@"))


def director_includes(files: Files, t: Team) -> tuple[list[str], list[str], list[str]]:
    approved, withheld, lines = [], [], []
    rules = files.resolve(t.root / "team" / "claude" / "rules")
    for name, row in t.assistants.items():
        if not is_director(row):
            continue
        folder = t.assistant_cwd(name)
        for path in _imports(files, folder / "CLAUDE.md"):
            if not files.resolve(folder / files.expanduser(path)).is_relative_to(rules):
                withheld.append(str(folder))
                lines.append(f"{name}: CLAUDE.md import {path} is outside {rules}; external imports left unapproved")
                break
        else:
            approved.append(str(folder))
    return approved, withheld, lines
