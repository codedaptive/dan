from __future__ import annotations

from typing import TYPE_CHECKING

from dan.runtime.quick_validation_note import quick_validation_note
from dan.runtime.validate_command import validate_command

if TYPE_CHECKING:
    from dan.runtime.team import Team


def validate_role_values(t: Team, land: str) -> dict[str, str]:
    if validate_command(t):
        return {
            "validate_tip": quick_validation_note(t),
            "validation_paragraph": (
                f"{quick_validation_note(t)} Nothing is promoted: a publish is the last step, and {t.orc_name()} "
                "records the quick validation result in the push message."
            ),
            "validate_row": (
                "| Validate the base branch's tip | none: the manifest names `validate`, so no full build, RIT or validation run starts; "
                f"{t.orc_name()} runs quick validation on `candidate` |"
            ),
            "validation_findings_note": "",
            "validation_finding_bullet": "",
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
        "validation_findings_note": (
            " Validation files its own findings (`validation#<n>`, each a FIX-FORWARD request; \"Validation\" "
            "above); this review files none for them."
        ),
        "validation_finding_bullet": (
            "\n- A validation failure becomes a finding (`validation#<n>`) and one FIX-FORWARD request to the "
            "zone of the squash that broke it, found by bisecting the squashes published since the last passing "
            "validation; the zone that owns the failing test is not the one asked. It closes when validation "
            "passes again, or when the squash that names it (`squash --fixes <id>`) is published."
        ),
    }
