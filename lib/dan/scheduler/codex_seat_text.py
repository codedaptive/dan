from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.team import Session

from .codex_plugin_root import codex_plugin_root
from .compaction_resume_text import compaction_resume_text
from .constants import (CODEX_COMMAND_ARGUMENTS, CODEX_COMMAND_LINE, CODEX_RESUME_LINE, REFRESH_COMMANDS,
                        RESUME_LINE)
from .team_refresh_commands import team_refresh_commands

if TYPE_CHECKING:
    from .runtime import Runtime

_COMMAND = re.compile(r"^/([a-z][a-z0-9-]*)(?: (.*))?$")
_CLEAR_PAIR = ("/start-clean", "/seat-resume")


def _command_path(rt: Runtime, root: Path | None, name: str) -> str:
    if not root:
        return f"commands/{name}.md in the ccdan plugin"
    command = root / "commands" / f"{name}.md"
    skill = root / "skills" / name / "SKILL.md"
    return str(skill if not rt.files.exists(command) and rt.files.exists(skill) else command)


def _refresh_words(rt: Runtime) -> set[str]:
    commands = (*team_refresh_commands(rt), *REFRESH_COMMANDS, *_CLEAR_PAIR)
    return {c.split(" ", 1)[0] for c in commands} - {"/clear"}


def codex_seat_text(rt: Runtime, s: Session, rec: dict, text: str, ctx: dict[str, str] | None = None) -> str:
    if text == "/compact" or text.startswith("/compact "):
        return "/compact"
    if text in (RESUME_LINE, "/recover-from-compact"):
        root = codex_plugin_root(rt, s, rec, ctx)
        recover = (str(root / "commands" / "recover-from-compact.md") if root
                   else "commands/recover-from-compact.md in the ccdan plugin")
        if text == RESUME_LINE:
            return compaction_resume_text(rt, s, recover)
        return CODEX_RESUME_LINE.format(recover=recover)
    match = _COMMAND.match(text)
    if not match or text.split(" ", 1)[0] not in _refresh_words(rt):
        return text
    path = _command_path(rt, codex_plugin_root(rt, s, rec, ctx), match[1])
    if match[2] is None:
        return CODEX_COMMAND_LINE.format(path=path)
    return CODEX_COMMAND_ARGUMENTS.format(path=path, args=match[2])
