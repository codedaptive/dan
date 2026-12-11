from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_blame(team: Team, a: dict, row: dict) -> dict | None:
    """§10.4 under [land] v55: C (row's commit) fails or hangs with tests no open validation finding holds (the
    target), and squashes published since the last pass P went untested. The target names that fail at P too
    (bisect_base) are blamed on no squash: the answer carries them under "at_base", with a note and a bisect record
    naming P, and open_validation_finding sends them to the zone that owns the failing code. The rest are bisected.
    The candidates are the published rows' own land commits (`landed`; a row without one counts as landed at its
    commit), once each in publish order, through C's last row, so a batch published at one commit is searched member
    by member. Bisect those of the rows after P's last row (a row holds P as its commit or its land; with no such row,
    all of them) with validation runs for the rest of the target; base and origin never move. The bisect's answer
    (bisect_answer) is the rows whose land is the breaking commit B, or C's rows with why the bisect is undecided;
    several rows (members the bisect can't split) are all named and the order goes to the zone that owns the failing
    code. When fewer than two candidates follow P and C publishes several rows, the answer is undecided: they share C.
    No bisect answer is given when nothing is left to bisect, or a probe did not finish (bisect_probe). None leaves the
    findings to open_validation_finding's own routing: v55 off, the row did not fail or hang, no new failing test, C
    is not a publish, the run at P did not finish, or neither an answer nor a test failing at P (nothing was skipped:
    C's one row is the only candidate since P)."""
    C = row["commit"]
    target = host.failing_names(row["tests"]) - set(host.open_validation_tests(team))
    if not team.v55 or row["result"] not in ("fail", "hung") or not target:
        return None
    log = _through_c(host.published_rows(team), C)
    at_c = [entry for entry in log if entry["commit"] == C]
    if not at_c:
        return None
    P = _last_pass(team, C)
    if P is None:
        return host.bisect_answer(at_c, P, C, None, f"no passing validation before C {C[:10]}")
    at_base = host.bisect_base(team, a, P, C, target)
    if at_base is None:
        return None
    answer = _bisect(team, a, log, at_c, P, C, target - at_base) if target - at_base else None
    if not at_base:
        return answer
    return (answer or {}) | {"at_base": {
        "tests": sorted(at_base),
        "note": f"; fails at the bisect's base {P[:10]} too, so no squash after it is blamed: sent to the zone that "
                f"owns the failing code",
        "bisect": {"from": P, "to": C, "breaking": None, "reason": f"fails at the base {P[:10]}"}}}


def _bisect(team: Team, a: dict, log: list[dict], at_c: list[dict], P: str, C: str, target: set[str]) -> dict | None:
    """The bisect answer for target over the candidates after P; None when nothing was skipped (_shared_c) or a probe
    did not finish."""
    after = _candidates_after(log, P)
    if len(after) < 2:
        return _shared_c(at_c, P, C)
    B, reason = host.bisect_published(team, a, P, after, target)
    if (B, reason) == (None, None):
        return None
    return host.bisect_answer(_blamed_rows(log, B, at_c), P, C, B, reason)


def _last_pass(team: Team, C: str) -> str | None:
    """The last validated commit other than C that passed Stage 6 (P); None when none has."""
    rows = host.validation_rows(team)
    return next((r["commit"] for r in reversed(rows) if r["commit"] != C and host.stage6_passed(rows, r["commit"])),
                None)


def _candidates_after(log: list[dict], P: str) -> list[str]:
    """The lands of the rows after P's last row, once each in publish order. A row holds P when P is its `commit`
    (where the base moved, as a pass usually is) or its `landed`. A pass no row holds leaves every land through C."""
    last = max((i for i, entry in enumerate(log) if P in (entry["commit"], _landed(entry))), default=-1)
    return list(dict.fromkeys(map(_landed, log[last + 1:])))


def _shared_c(at_c: list[dict], P: str, C: str) -> dict | None:
    """With fewer than two candidates after P: undecided when several rows share C, else None (nothing skipped)."""
    return host.bisect_answer(at_c, P, C, None, f"{len(at_c)} squashes share C {C[:10]}") if len(at_c) > 1 else None


def _blamed_rows(log: list[dict], B: str | None, at_c: list[dict]) -> list[dict]:
    """The rows whose land is B; C's rows when the bisect named no B."""
    return [entry for entry in log if _landed(entry) == B] if B else at_c


def _through_c(log: list[dict], C: str) -> list[dict]:
    """The published rows up to and including C's last one; none when no row has commit C."""
    last = max((i for i, entry in enumerate(log) if entry["commit"] == C), default=-1)
    return log[:last + 1]


def _landed(entry: dict) -> str:
    """The integration commit entry's own land made; a row written without `landed` counts as landed at its commit."""
    return entry.get("landed", entry["commit"])
