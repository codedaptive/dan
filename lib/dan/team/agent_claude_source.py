from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.harness.family_of import family_of

if TYPE_CHECKING:
    from dan.ports.files import Files


def agent_claude_source(files: Files, path: Path) -> tuple[str, str] | None:
    """The model and body of the role file at path when its front matter names a Claude model; else None."""
    if not files.exists(path):
        return None
    lines = files.read_text(path).splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    model = ""
    for number, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            if family_of(model) != "anthropic":
                return None
            return model, "\n".join(lines[number + 1:]).strip()
        if line.startswith("model:"):
            model = line.removeprefix("model:").strip()
    return None
