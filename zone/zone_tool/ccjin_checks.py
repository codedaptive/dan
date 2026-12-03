"""A ccjin team's test of one target, with zone-tool's rules read from ccjin's answers (ccjin_test)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
from collections.abc import Mapping
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_exit import NO_CHECKS, NO_VERDICT
from zone_tool.ccjin_level import ccjin_level
from zone_tool.ccjin_selector import ccjin_selector
from zone_tool.lane_jin_checks import lane_jin_checks


def ccjin_test(root: Path, target: str, group: str, call: Callable[[Path, list[str]], dict],
               environ: Mapping[str, str]) -> tuple[int, bool]:
    """(rc, made) for target's checks at the level group's run resolves to, asking ccjin through call(root, words)
    (ccjin_run_log, which calls ccjin_json).

    ccjin_level resolves the level (for the integration group, zone when the target selects a check there, else
    integration), the selector words (ccjin_selector) and their status at that level:
    - owns lane, target its zone or the repo root: the ids the manifest's jin_checks lists for the level, in full and
      in listed order; a lane listing none gives NO_CHECKS with no ccjin call, and a nameless lane (nameless_lane)
      NO_VERDICT, its one line the stderr line of lane_jin_checks;
    - otherwise (any other folder, or a file) the folder form, `--level <level> <target>`.
    A status with an error, with problems or with no checks list prints why and gives NO_VERDICT; an empty checks
    list prints `test-one: <target>: no <level> checks` and gives NO_CHECKS. Then, each `run` printed as
    `ccjin run <words>` and its answer after it:
    - the type check first: the level-unit checks of kind command that the unit selector words select, in one call
      (an owns lane that lists no unit checks has none); exit 1 stops here with rc 1, any other nonzero exit with
      NO_VERDICT;
    - each other check whose last receipt failed and whose runner is pytest runs `<id> --failed` alone: exit 1 is
      that check's failure, with no whole run; any other exit sends it to the whole call;
    - the rest in one call: exit 1 is a failure, any exit but 0 and 1 leaves a check with no verdict.
    rc (SPEC-build-job-exit section 3 item 4): 1 when any check failed, else NO_VERDICT when one has no verdict, else
    0. made: the whole call (the last) ran a check (`"answered": false`). The type-check call and the --failed calls
    never count, so one test counts at most one whole run against the budget."""
    resolved = ccjin_level(environ, root, target, group, call)
    if isinstance(resolved, int):
        return resolved, False
    level, words, status = resolved
    if (stop := _stop(status)) is not None:
        return stop, False
    if not status["checks"]:
        print(f"test-one: {target}: no {level} checks", flush=True)
        return NO_CHECKS, False
    unit = status if level == "unit" else _unit_status(root, target, words, environ, call)
    if (stop := _stop(unit)) is not None:
        return stop, False
    typed = [c["id"] for c in unit["checks"] if c["kind"] == "command" and c.get("level") == "unit"]
    if typed and (typed_exit := _run(root, typed, call)["exit"]) != 0:
        return (1 if typed_exit == 1 else NO_VERDICT), False
    return _checks_rc(root, [c for c in status["checks"] if c["id"] not in typed], call)


def _checks_rc(root: Path, checks: list[dict], call) -> tuple[int, bool]:
    """(rc, made) for the checks after the type check: the --failed runs, then the whole call."""
    failed, no_verdict, made, whole = False, False, False, []
    for check in checks:
        if _failed_pytest(root, check, call) and _run(root, [check["id"], "--failed"], call)["exit"] == 1:
            failed = True
            continue
        whole.append(check["id"])
    if whole:
        answer = _run(root, whole, call)
        made = any(not c.get("answered") for c in answer.get("checks", []))
        failed = failed or answer["exit"] == 1
        no_verdict = answer["exit"] not in (0, 1)
    # SPEC-build-job-exit section 3 item 4's choice: a failure is a fact, so it wins over a check with no verdict.
    return (1 if failed else NO_VERDICT if no_verdict else 0), made


def _unit_status(root: Path, target: str, words: list[str], environ: Mapping[str, str], call) -> dict:
    """ccjin's status of the unit checks a run at another level type-checks with. An owns lane's ids (words is not
    [target]) with no unit list select none, asked of nobody: `status --level unit` with no words selects every
    check."""
    found = lane_jin_checks(environ)
    if words != [target] and found is not None and not found[1].get("unit"):
        return {"checks": []}
    return call(root, ["status", "--level", "unit", *(ccjin_selector(environ, root, target, "unit") or [target])])


def _stop(answer: dict) -> int | None:
    """NO_VERDICT for an answer that gives no checks to run, after printing why: ccjin's error answer (a missing
    tool, a broken seam, a usage error, output that is not JSON), problems in a check file, or no checks list; else
    None."""
    if "error" in answer:
        detail = answer.get("reason") or answer.get("what") or answer.get("tool") or ""
        print(f"ccjin {answer.get('verb', '')}: {answer['error']}" + (f": {detail}" if detail else ""), flush=True)
        return NO_VERDICT
    if problems := answer.get("problems"):
        for p in problems:
            print(f"{p['file']}:{p['line']}:{p['col']}: {p['what']} ({p['fix']})" if isinstance(p, dict) else p,
                  flush=True)
        return NO_VERDICT
    if "checks" not in answer:
        print(f"ccjin {answer.get('verb', '')}: the answer has no checks list", flush=True)
        return NO_VERDICT
    return None


def _failed_pytest(root: Path, check: dict, call) -> bool:
    """Whether check's last receipt failed and its runner is pytest (`show <receipt>` names pytest among its tools):
    only such a check can narrow to its failing tests; a command check has no test entries."""
    verdict = check["verdict"]
    failed = verdict == "failed" or (verdict == "unproven" and check.get("receipt_verdict") == "failed")
    if not failed or check["kind"] != "test" or not check.get("receipt"):
        return False
    return "pytest" in (call(root, ["show", check["receipt"]]).get("tools") or {})


def _run(root: Path, words: list[str], call) -> dict:
    """One `ccjin run <words>`: the command line printed before it, each check's answer and ccjin's next step after."""
    print("ccjin run " + " ".join(words), flush=True)
    answer = call(root, ["run", *words])
    _stop(answer)
    for c in answer.get("checks", []):
        how = (f"answered from receipt {c.get('receipt')}" if c.get("answered")
               else f"ran {c.get('ran_seconds')} s, receipt {c.get('receipt')}")
        print(f"{c['id']}  {c['kind']}  {c['verdict']}  {how}")
        for f in c.get("failures", []):
            print(f"    {f['name']}: {f['message']}")
        if c.get("reason"):
            print(f"    reason: {c['reason']}")
    print(f"next: {answer.get('next', '')}", flush=True)
    return answer
