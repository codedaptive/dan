from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def placed_failures(team: Team, rec: dict, failures: list[str]) -> tuple[list[str], list[str]]:
    """G7's failures split, each part in the order given (SPEC v5.5 §8 step 3): (placed, placeless). Placed are those
    that start `<path>:<line>` and those whose missing item (missing_name) a member's diff removed
    (removed_name_members); failing_members routes them. Placeless are the rest, which name no place and lie on no
    squash: with no member traced, off_path_failure takes them with the failures no member matched; beside a send-back
    those not already on rec's "g7_placeless" ride on the rest's landing record when a rest lands again, else are
    filed to orc with the send-back (SPEC v5.5 §11). Nothing is filed here."""
    placed, placeless = [], []
    for failure in failures:
        placed_one = host.re.match(r"[^\s:]+:\d+", failure) or _removed_by_member(team, rec, failure)
        (placed if placed_one else placeless).append(failure)
    return placed, placeless


def _removed_by_member(team: Team, rec: dict, failure: str) -> bool:
    """Whether the failure names a missing item that some member's diff removes."""
    name = host.missing_name(failure)
    return bool(name and host.removed_name_members(team, rec, name))
