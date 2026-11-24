from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def placed_failures(team: Team, rec: dict, failures: list[str]) -> list[str]:
    """The failures that start `<path>:<line>`, in order; each placeless one is filed to orc (g7_fix_forward)."""
    placed = []
    for failure in failures:
        if host.re.match(r"[^\s:]+:\d+", failure):
            placed.append(failure)
        else:
            host.g7_fix_forward(team, rec, None, failure)
    return placed
