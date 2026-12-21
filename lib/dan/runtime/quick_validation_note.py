from __future__ import annotations

from typing import TYPE_CHECKING

from dan.runtime.validate_command import validate_command

if TYPE_CHECKING:
    from dan.runtime.team import Team


def quick_validation_note(t: Team) -> str:
    return (
        f"The manifest names `validate`, so Stage 7 starts no run and there is no G9: {t.orc_name()} runs quick "
        f"validation (`{validate_command(t)}`) on `candidate` before the candidate-to-main push."
    )
