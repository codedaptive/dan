from __future__ import annotations

from typing import TYPE_CHECKING

from dan.runtime.validate_command import validate_command

if TYPE_CHECKING:
    from dan.runtime.team import Team


def orc_validation_paragraph(t: Team, L: str) -> str:
    if cmd := validate_command(t):
        return (
            "Your manifest names `validate`, so no full build, RIT or validation run starts. Quick validation, an hour "
            f"at most, is the gate between `candidate` and `main`: run `{cmd}` on `candidate` before the "
            "candidate-to-main push and record the result in the push message. A hotfix does not wait for it."
        )
    return (
        f"`{L} validate-run` tests the tip of `{t.base}` afterwards, and a failure opens a fix work order for the "
        "zone of the squash that broke it (fix forward)."
    )
