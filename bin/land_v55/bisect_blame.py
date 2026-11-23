from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_blame(team: Team, a: dict, row: dict) -> dict | None:
    """§10.4 under [land] v55: C (row's commit) fails or hangs with tests no open validation finding holds (the
    target), and squashes published since the last pass P went untested. The candidates are the published rows' own
    land commits (`landed`; a row without one counts as landed at its commit), once each in publish order, through
    C's last row, so a batch published at one commit is searched member by member. Bisect those after P with
    validation runs for the target; base and origin never move. Returns where the new findings go (bisect_answer):
    the rows whose land is the breaking commit B, or C's rows with why the bisect is undecided; several rows (members
    the bisect can't split) are all named and the order goes to the zone that owns the failing code. When fewer than
    two candidates follow P and C publishes several rows, the answer is undecided: they share C. None leaves the
    findings to open_validation_finding's own routing: v55 off, the row did not fail or hang, no new failing test, C
    is not a publish, or nothing was skipped (C's one row is the only candidate since P)."""
    C = row["commit"]
    target = host.failing_names(row["tests"]) - set(host.open_validation_tests(team))
    if not team.v55 or row["result"] not in ("fail", "hung") or not target:
        return None
    log = _through_c(host.published_rows(team), C)
    at_c = [entry for entry in log if entry["commit"] == C]
    if not at_c:
        return None
    lands = list(dict.fromkeys(map(_landed, log)))
    rows = host.validation_rows(team)
    P = next((r["commit"] for r in reversed(rows) if r["commit"] != C and host.stage6_passed(rows, r["commit"])), None)
    if P is None:
        return host.bisect_answer(at_c, P, C, None, f"no passing validation before C {C[:10]}")
    # The candidates follow P's land; a pass at a commit the log does not hold leaves every land through C.
    after = lands[lands.index(P) + 1:] if P in lands else lands
    if len(after) < 2:
        return host.bisect_answer(at_c, P, C, None, f"{len(at_c)} squashes share C {C[:10]}") if len(at_c) > 1 else None
    B, reason = host.bisect_published(team, a, P, after, target)
    return host.bisect_answer([entry for entry in log if _landed(entry) == B] if B else at_c, P, C, B, reason)


def _through_c(log: list[dict], C: str) -> list[dict]:
    """The published rows up to and including C's last one; none when no row has commit C."""
    last = max((i for i, entry in enumerate(log) if entry["commit"] == C), default=-1)
    return log[:last + 1]


def _landed(entry: dict) -> str:
    """The integration commit entry's own land made; a row written without `landed` counts as landed at its commit."""
    return entry.get("landed", entry["commit"])
