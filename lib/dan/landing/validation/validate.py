from __future__ import annotations

from functools import partial

from dan.landing.bisect.search import bisect_blame
from dan.landing.checks.proof import failures, live_tests, prove_commit, result_ids
from dan.landing.checks.proof_cause import proof_cause
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.landing.refusal import refusal
from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.landing.refusal_notice import refusal_notice
from dan.landing.records.lines import append_row, read_rows
from dan.landing.review.reports import tell_bob
from dan.landing.shared.commands import now
from dan.landing.validation.reruns import sort_failures
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .check import check_at
from .disk import disk_check
from .findings import apply_validation_findings
from .history import validation_rows
from .land_check_fault import land_check_fault
from .log_folder import log_folder
from .outcomes import validation_test_rows
from .step_lines import step_lines
from .survey import slow_report
from .row_platform import row_platform
from .tool_fault_notice import tool_fault_notice


def validate_one(ports: LandingPorts, team: Team, a: dict, C: str) -> dict:
    """Record validation of C, suppressing repeated identical tool faults and leaving C due on a fault.

    Jin proofs run once. Land-check retries an unfinished run once and sorts load failures
    before recording. A refusal is unproven without a retry. Only completed runs update findings.
    """
    from dan.model.jin_index_unavailable import JinIndexUnavailable

    try:
        if jin2(team.m):
            return _validate_proof(ports, team, a, C)
        row = _validate_one_row(ports, team, a, C)
        row["platform"] = row_platform(a)
    except (ToolFault, JinIndexUnavailable) as exc:
        detail = str(exc)
        if isinstance(exc, ToolFault):
            tool_fault_notice(ports, team, C, detail)
        row = {"time": now(ports), "commit": C, "platform": row_platform(a),
               "result": "could not run", "detail": detail, "tests": []}
        path = team.dir / "validation-results.jsonl"
        last = next((r for r in reversed(read_rows(ports.files, path, missing_ok=True))
                     if r.get("commit") == C and row_platform(r) == row["platform"]), {})
        if (last.get("result"), last.get("detail")) != (row["result"], detail):
            append_row(ports.files, path, row)
        return row
    if row["result"] in ("pass", "fail") and step_lines(ports, team, a, C) == []:
        row |= {"result": "toolchain", "tests": [], "detail": f"no step lines: steps = true, but the suite command "
                f"{a.get('suite')} printed no 'PASS|FAIL|HUNG <name> (<N> s)' line"}
        _record(ports, team, C, row)
        return row
    if row["result"] in ("fail", "hung"):
        sort_failures(ports, team, a, C, row)
    _record(ports, team, C, row)
    if row["result"] not in ("broken", "unproven", "no checks", "error", "toolchain"):
        tests = [test for test in row["tests"] if test["result"] != "load"]
        apply_validation_findings(ports, team, C, tests, row["time"], blame=bisect_blame(ports, team, a, row))
    return row


def _validate_proof(ports: LandingPorts, team: Team, a: dict, C: str) -> dict:
    answer = prove_commit(ports, team, C, faults=True)
    row = {"time": now(ports), "commit": C, "platform": row_platform(a),
           "result_ids": result_ids(answer), "exit": answer["exit"]}
    if not team.lab:
        row["v54"] = True
    names = failures(answer)
    if answer["exit"] == 0:
        row.update(result="pass", tests=[])
    elif answer["exit"] != 1 or answer["remaining"] or not names:
        detail = proof_cause(answer)
        pending = [test["test"] for test in answer["tests"] if test["result_id"] is None]
        if pending:
            detail += f": unanswered {', '.join(pending)}"
        row.update(result="unproven", detail=detail, tests=[])
        _record(ports, team, C, row)
        return row
    tests = live_tests(answer, names)
    live = row | {"result": "fail" if answer["exit"] else "pass", "tests": tests}
    blame = bisect_blame(ports, team, a, live)
    append_row(ports.files, team.dir / "validation-results.jsonl", live if answer["exit"] else row)
    apply_validation_findings(ports, team, C, tests, row["time"], blame=blame)
    return live


def _record(ports: LandingPorts, team: Team, C: str, row: dict) -> None:
    last = next((earlier for earlier in reversed(validation_rows(ports, team))
                 if earlier.get("commit") == C and row_platform(earlier) == row["platform"]), {})
    append_row(ports.files, team.dir / "validation-results.jsonl", row)
    if "refused" in row:
        refusal_notice(ports, team, C, row["refused"])
        return
    if (last.get("result"), last.get("detail")) == (row["result"], row.get("detail")):
        return
    if row["result"] in ("error", "toolchain"):
        msg = f"validation could not run on {C[:10]}: {row.get('detail', row['result'])}"
        team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
        tell_bob(team, f"codeteam {team.manifest.stem}: validation check not run", msg, ports=ports)
    elif row["result"] in ("broken", "unproven"):
        msg = f"codeteam {team.manifest.stem}: validation of {C[:10]} ended {row['result']} ({row['detail']})"
        if "result_ids" not in row:
            msg += f"; it was rerun once; both runs' output is in {log_folder(ports, team)}/{C}.log"
        team.notify("creator", "NOTE", msg + "; not filed as a finding and does not count as passed")


def _check_refusal(ports: LandingPorts, team: Team, a: dict, res: dict) -> dict:
    if res["result"] not in ("pass", "fail"):
        return res
    output = res.get("tail", "") + "\n" + res.get("detail", "")
    reason = refusal(ports, int(res["result"] == "fail"), output.replace("|", "\n").splitlines())
    if reason is None:
        return res
    refusal_fault(ports, team, a.get("path", ""), reason, res.get("seconds") or 0)
    return res | {"result": "unproven", "detail": "refused: " + reason, "refused": reason}


def _validate_one_row(ports: LandingPorts, team: Team, a: dict, C: str) -> dict:
    def run() -> tuple[dict, list[dict], bool]:
        res = check_at(ports, team, a, C, "validation", partial(disk_check, ports) if not a.get("local") else None)
        if reason := land_check_fault(res):
            raise ToolFault(reason)
        tests = validation_test_rows(ports, team, a, C, res)
        broken = res["result"] == "broken"
        return res, tests, broken

    res, tests, broken = run()
    if res["result"] in ("broken", "unproven"):
        res, tests, broken = run()
    res = _check_refusal(ports, team, a, res)
    if not a.get("local") and int(a.get("slow_ms", 0)) and res["result"] in ("pass", "fail"):
        try:
            slow_report(ports, team, a, C)
        except Exception as ex:
            res["slow_report_error"] = f"{type(ex).__name__}: {ex}"
    row = {"time": res["time"], "commit": C, "result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    row.update({key: res[key] for key in ("detail", "disk", "slow_report_error", "refused") if key in res})
    if broken:
        detail = res.get("detail", "the run ended broken")
        row |= {"result": "broken", "detail": detail}
    if not team.lab:
        row["v54"] = True
    return row
