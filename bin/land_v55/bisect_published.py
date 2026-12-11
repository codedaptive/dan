from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_published(team: Team, a: dict, P: str, commits: list[str],
                     target: set[str]) -> tuple[str | None, str | None]:
    """Search commits (the published squashes after P, the failed one C last) the way bisect_landing does, then run
    the one it names again unless that is C. Returns the breaking commit, or None and why the search is undecided;
    (None, None) at once when a step's probe did not finish (bisect_step), so nothing is blamed."""
    C = commits[-1]
    cand = list(range(len(commits)))
    while len(cand) > 1:
        mid = cand[len(cand) // 2 - 1]
        bad, reason = host.bisect_step(team, a, P, C, commits[mid], target)
        if bad is None:
            return None, None
        if reason:
            return None, reason
        cand = [i for i in cand if i <= mid] if bad else [i for i in cand if i > mid]
    B = commits[cand[0]]
    if B == C:
        return B, None
    bad, reason = host.bisect_step(team, a, P, C, B, target, confirm=True)
    if bad is None:
        return None, None
    if reason:
        return None, reason
    return (B, None) if bad else (None, f"{B[:10]} passed when run again: flaky")
