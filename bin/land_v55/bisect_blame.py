from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_blame(team: Team, a: dict, row: dict) -> dict | None:
    """§10.4 under [land] v55: C (row's commit) fails or hangs with tests no open validation finding holds (the
    target), and squashes published since the last pass P went untested. Bisect them with validation runs for the
    target; base and origin never move. Returns where the new findings go: the breaking squash's zone, or C's zone
    with why the bisect is undecided. None leaves them to open_validation_finding's own routing: v55 off, the row did
    not fail or hang, no new failing test, C is not a publish, or nothing was skipped (C is the only publish
    since P)."""
    C = row["commit"]
    target = host.failing_names(row["tests"]) - set(host.open_validation_tests(team))
    if not team.v55 or row["result"] not in ("fail", "hung") or not target:
        return None
    log = host.published_rows(team)
    commits = [entry["commit"] for entry in log]
    if C not in commits:
        return None
    commits = commits[:commits.index(C) + 1]
    rows = host.validation_rows(team)
    P = next((r["commit"] for r in reversed(rows) if r["commit"] != C and host.stage6_passed(rows, r["commit"])), None)
    if P is None:
        return host.bisect_answer(log[commits.index(C)], P, C, None, f"no passing validation before C {C[:10]}")
    # The candidates follow P's publish; a pass at a commit the log does not hold leaves every publish through C.
    after = commits[commits.index(P) + 1:] if P in commits else commits
    if len(after) < 2:
        return None
    B, reason = host.bisect_published(team, a, P, after, target)
    return host.bisect_answer(log[commits.index(B or C)], P, C, B, reason)
