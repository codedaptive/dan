from __future__ import annotations

from typing import TYPE_CHECKING

from dan.runtime.quick_validation_note import quick_validation_note
from dan.runtime.validate_command import validate_command

if TYPE_CHECKING:
    from dan.runtime.team import Team


def validate_role_values(t: Team, land: str) -> dict[str, str]:
    if cmd := validate_command(t):
        return {
            "validate_tip": quick_validation_note(t),
            "validation_paragraph": (
                "The manifest names `validate`, so Stage 7 starts no run and there is no G9. Nothing is promoted: "
                f"a publish is the last step. {t.orc_name()} runs quick validation (`{cmd}`) on `candidate` before "
                "the candidate-to-main push and records the result in the push message."
            ),
            "validate_row": (
                "| Validate the base branch's tip | none: the manifest names `validate`, so Stage 7 starts no run; "
                f"{t.orc_name()} runs quick validation on `candidate` |"
            ),
        }
    return {
        "validate_tip": f"Validation (`{land} validate-run`) tests `{t.base}`'s tip.",
        "validation_paragraph": (
            f"`{land} validate-run [--once]` tests the base branch's tip. Nothing is promoted: a publish is the last "
            "step. A validation failure becomes a finding (`validation#<n>`) and one FIX-FORWARD request to the "
            "coordinator of the zone of the squash that broke it (the orchestrator for `orc`), found by bisecting "
            "the squashes published since the last pass, not to the zone that owns the test. It is a request for a "
            "lead there, not a fix work order. The finding closes when validation passes again, or when the squash "
            "that names it (`squash --fixes`) is published."
        ),
        "validate_row": f"| Validate the base branch's tip | `{land} validate-run [--once]` |",
    }
