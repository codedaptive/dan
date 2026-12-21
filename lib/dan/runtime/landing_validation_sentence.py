from __future__ import annotations

from typing import TYPE_CHECKING

from dan.runtime.quick_validation_note import quick_validation_note
from dan.runtime.validate_command import validate_command

if TYPE_CHECKING:
    from dan.runtime.team import Team


def landing_validation_sentence(t: Team) -> str:
    if validate_command(t):
        return f"A publish is the last step. {quick_validation_note(t)} "
    return f"A publish is the last step; `validate-run` tests the tip of `{t.base}` and failures are fixed forward. "
