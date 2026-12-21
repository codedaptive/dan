from __future__ import annotations

from dan.landing.bisect.probes import bisect_base, bisect_step, failing_names
from dan.landing.checks.proof import prove_commit
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.review.findings import all_findings
from dan.landing.review.publications import published_rows
from dan.landing.validation.history import last_pass, validation_rows
from dan.landing.validation.tool_fault_notice import tool_fault_notice
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def bisect_published(
    ports: LandingPorts, team: Team, a: dict, P: str, commits: list[str], target: set[str]
) -> tuple[str | None, str | None]:
    """Search commits (the published squashes after P, the failed one C last) the way bisect_landing does, then run
    the one it names again unless that is C. Returns the breaking commit, or None and why the search is undecided;
    (None, None) at once when a step's probe did not finish (bisect_step), so nothing is blamed."""
    C = commits[-1]
    cand = list(range(len(commits)))
    while len(cand) > 1:
        mid = cand[len(cand) // 2 - 1]
        bad, reason = bisect_step(ports, team, a, P, C, commits[mid], target)
        if bad is None:
            return None, None
        if reason:
            return None, reason
        cand = [i for i in cand if i <= mid] if bad else [i for i in cand if i > mid]
    B = commits[cand[0]]
    if B == C or jin2(team.m):
        return B, None
    bad, reason = bisect_step(ports, team, a, P, C, B, target, confirm=True)
    if bad is None:
        return None, None
    if reason:
        return None, reason
    return (B, None) if bad else (None, f"{B[:10]} passed when run again: flaky")


def bisect_blame(ports: LandingPorts, team: Team, a: dict, row: dict) -> dict | None:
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
    target = failing_names(row["tests"]) - set(open_validation_tests(ports, team))
    if not team.v55 or row["result"] not in ("fail", "hung") or not target:
        return None
    log = _through_c(published_rows(ports, team), C)
    at_c = [entry for entry in log if entry["commit"] == C]
    if not at_c:
        return None
    try:
        P = _last_pass(ports, team, C)
    except ToolFault:
        return None
    if P is None:
        return bisect_answer(at_c, P, C, None, f"no passing validation before C {C[:10]}")
    at_base = bisect_base(ports, team, a, P, C, target)
    if at_base is None:
        return None
    answer = _bisect(ports, team, a, log, at_c, P, C, target - at_base) if target - at_base else None
    if not at_base:
        return answer
    return (answer or {}) | {
        "at_base": {
            "tests": sorted(at_base),
            "note": f"; fails at the bisect's base {P[:10]} too, so no squash after it is blamed: sent to the zone that "
            f"owns the failing code",
            "bisect": {"from": P, "to": C, "breaking": None, "reason": f"fails at the base {P[:10]}"},
        }
    }


def _bisect(
    ports: LandingPorts, team: Team, a: dict, log: list[dict], at_c: list[dict], P: str, C: str, target: set[str]
) -> dict | None:
    """The bisect answer for target over the candidates after P; None when nothing was skipped (_shared_c) or a probe
    did not finish."""
    after = _candidates_after(log, P)
    if len(after) < 2:
        return _shared_c(at_c, P, C)
    B, reason = bisect_published(ports, team, a, P, after, target)
    if (B, reason) == (None, None):
        return None
    return bisect_answer(_blamed_rows(log, B, at_c), P, C, B, reason)


def _last_pass(ports: LandingPorts, team: Team, C: str) -> str | None:
    """The last Stage 6 pass other than C; None if absent. Raises ToolFault if Jin cannot run."""
    rows = validation_rows(ports, team)
    if jin2(team.m):
        for row in reversed(rows):
            commit = row["commit"]
            if commit == C:
                continue
            try:
                if prove_commit(ports, team, commit, faults=True)["exit"] == 0:
                    return commit
            except ToolFault as exc:
                tool_fault_notice(ports, team, commit, str(exc))
                raise
        return None
    return last_pass(rows, C)


def _candidates_after(log: list[dict], P: str) -> list[str]:
    """The lands of the rows after P's last row, once each in publish order. A row holds P when P is its `commit`
    (where the base moved, as a pass usually is) or its `landed`. A pass no row holds leaves every land through C."""
    last = max((i for i, entry in enumerate(log) if P in (entry["commit"], _landed(entry))), default=-1)
    return list(dict.fromkeys(map(_landed, log[last + 1 :])))


def _shared_c(at_c: list[dict], P: str, C: str) -> dict | None:
    """With fewer than two candidates after P: undecided when several rows share C, else None (nothing skipped)."""
    return bisect_answer(at_c, P, C, None, f"{len(at_c)} squashes share C {C[:10]}") if len(at_c) > 1 else None


def _blamed_rows(log: list[dict], B: str | None, at_c: list[dict]) -> list[dict]:
    """The rows whose land is B; C's rows when the bisect named no B."""
    return [entry for entry in log if _landed(entry) == B] if B else at_c


def _through_c(log: list[dict], C: str) -> list[dict]:
    """The published rows up to and including C's last one; none when no row has commit C."""
    last = max((i for i, entry in enumerate(log) if entry["commit"] == C), default=-1)
    return log[: last + 1]


def _landed(entry: dict) -> str:
    """The integration commit entry's own land made; a row written without `landed` counts as landed at its commit."""
    return entry.get("landed", entry["commit"])


def bisect_answer(rows: list[dict], P: str | None, C: str, B: str | None, reason: str | None) -> dict:
    """bisect_blame's bisect answer, for the target tests that do not fail at the bisect's base: rows are the
    published rows whose land is B, or C's rows when the bisect is undecided. One row: its zone, and a note naming its
    squash. Several (members the bisect can't split): zone None and a note naming every member, so
    open_validation_finding sends the order to validation_zone, the zone that owns the failing code."""
    bisect = {"from": P, "to": C, "breaking": B, "reason": reason}
    if len(rows) == 1:
        entry = rows[0]
        note = (
            f"; bisect {P[:10]}..{C[:10]} names {B[:10]}, squash {entry['change_id']} from zone/{entry['zone']}"
            if B
            else f"; bisect undecided ({reason}): sent to zone/{entry['zone']}, which published C {C[:10]}"
        )
        return {"zone": entry["zone"], "note": note, "bisect": bisect}
    members = ", ".join(f"{entry['change_id']} from zone/{entry['zone']}" for entry in rows)
    note = (
        f"; bisect {P[:10]}..{C[:10]} names {B[:10]}, which lands squashes {members}"
        if B
        else f"; bisect undecided ({reason}): C {C[:10]} publishes squashes {members}"
    )
    return {"zone": None, "note": note + ": sent to the zone that owns the failing code", "bisect": bisect}


def open_validation_tests(ports: LandingPorts, team: Team) -> list[str]:
    return list(
        dict.fromkeys(
            fix["test"] for fix in all_findings(team, ports=ports) if fix["state"] == "open" and fix.get("by") == "validation"
        )
    )
