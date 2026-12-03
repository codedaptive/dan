from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def placed_failures(team: Team, rec: dict, failures: list[str]) -> list[str]:
    """The failures failing_members routes, in order: those that start `<path>:<line>`, and a placeless one whose
    missing item (missing_name) a member's diff removed (removed_name_members, SPEC v5.5 §8 step 3). Each other
    placeless one is filed to orc (g7_fix_forward)."""
    placed = []
    for failure in failures:
        if host.re.match(r"[^\s:]+:\d+", failure) or _removed_by_member(team, rec, failure):
            placed.append(failure)
        else:
            host.g7_fix_forward(team, rec, None, failure)
    return placed


def _removed_by_member(team: Team, rec: dict, failure: str) -> bool:
    """Whether the failure names a missing item that some member's diff removes."""
    name = host.missing_name(failure)
    return bool(name and host.removed_name_members(team, rec, name))
