from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.runtime.team import Team


def validate_command(t: Team) -> str:
    command = t.m.get("validate")
    return command.strip() if isinstance(command, str) else ""
