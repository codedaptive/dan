from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from .constants import REFRESH_COMMANDS

if TYPE_CHECKING:
    from .runtime import Runtime


def team_refresh_commands(rt: Runtime) -> Sequence[str]:
    return rt.team.cfg.get("refresh_commands") or REFRESH_COMMANDS
