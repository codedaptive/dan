import re
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

from dan.model.errors import FileError
from dan.model.is_director import is_director
from dan.ports.files import Files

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


def director_includes(files: Files, root: Path, assistants: Mapping[str, Any],
                      cwd: Callable[[str], Path]) -> tuple[list[str], list[str], list[str]]:
    approved, withheld, lines = [], [], []
    rules = files.resolve(root / "team" / "claude" / "rules")
    for name, row in assistants.items():
        if not is_director(row):
            continue
        folder = cwd(name)
        for path in _imports(files, folder / "CLAUDE.md"):
            target = folder / files.expanduser(path)
            try:
                resolved = files.resolve(target)
            except FileError as error:
                withheld.append(str(folder))
                lines.append(f"{name}: CLAUDE.md import {path} cannot be resolved ({error.strerror}); "
                             "external imports left unapproved")
                break
            if not resolved.is_relative_to(rules):
                withheld.append(str(folder))
                lines.append(f"{name}: CLAUDE.md import {path} is outside {rules}; external imports left unapproved")
                break
        else:
            approved.append(str(folder))
    return approved, withheld, lines
