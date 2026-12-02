"""A ccjin team's test of one target, with zone-tool's rules read from ccjin's answers (ccjin_test)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
from collections.abc import Mapping
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_level import ccjin_level
from zone_tool.ccjin_selector import ccjin_selector
from zone_tool.lane_jin_checks import lane_jin_checks


def ccjin_test(root: Path, target: str, group: str, call: Callable[[Path, list[str]], dict],
               environ: Mapping[str, str]) -> tuple[int, bool]:
    """(rc, made) for target's checks of group's level, asking ccjin through call(root, words)
    (ccjin_run_log, which calls ccjin_json).

    The selector words (ccjin_selector) name the checks, in one of two forms:
    - owns lane, target its zone or the repo root (ccjin_selector): the ids the manifest's jin_checks lists for the
      level, in full and in listed order;
    - otherwise (any other folder, or a file) the folder form, `--level <level> <target>`.
    An owns lane that lists no checks for the level prints one line naming `jin_checks.<level>` and gives rc 2, with
    no ccjin call; so does a nameless lane (nameless_lane) with target its zone or the repo root, its one line the
    stderr line of lane_jin_checks. `status --level <level> <words>` selects the checks: a check file's problems print and give rc 2.
    With no check selected, `status <words>` asks for one at any level: none (ccjin selects a check by the folder of
    its jin.toml, and target holds none at or under it) prints one line saying so and gives rc 2; some prints
    `test-one: <target>: no tests` and gives rc 0, since no check at a level is nothing to run. Then, each `run`
    printed as `ccjin run <words>` and its answer after it:
    - the type check first: the level-unit checks of kind command that the unit selector words select, in one call
      (an owns lane that lists no unit checks has none); a nonzero exit stops here, rc 1;
    - each other check whose last receipt failed and whose runner is pytest runs `<id> --failed` alone: exit 1 is
      that check's failure, with no whole run; any other exit sends it to the whole call;
    - the rest in one call.
    rc is 0 when every call without --failed exited 0 and no --failed call exited 1, else 1. made: the whole call
    (the last) ran a check (`"answered": false`). The type-check call and the --failed calls never count, so one
    test counts at most one whole run against the budget."""
    level = ccjin_level(group)
    words = ccjin_selector(environ, root, target, level)
    if words is None:
        return 2, False
    status = call(root, ["status", "--level", level, *words])
    if (stop := _stop(status)) is not None:
        return stop, False
    if not status["checks"]:
        return _none_at_level(root, target, words, call), False
    unit = status if level == "unit" else _unit_status(root, target, words, environ, call)
    if (stop := _stop(unit)) is not None:
        return stop, False
    typed = [c["id"] for c in unit["checks"] if c["kind"] == "command" and c.get("level") == "unit"]
    if typed and _run(root, typed, call)["exit"] != 0:
        return 1, False
    rc, whole, made = 0, [], False
    for check in status["checks"]:
        if check["id"] in typed:
            continue
        if _failed_pytest(root, check, call) and _run(root, [check["id"], "--failed"], call)["exit"] == 1:
            rc = 1
            continue
        whole.append(check["id"])
    if whole:
        answer = _run(root, whole, call)
        made = any(not c.get("answered") for c in answer.get("checks", []))
        rc = rc or int(answer["exit"] != 0)
    return rc, made


def _unit_status(root: Path, target: str, words: list[str], environ: Mapping[str, str], call) -> dict:
    """ccjin's status of the unit checks a run at another level type-checks with. An owns lane's ids (words is not
    [target]) with no unit list select none, asked of nobody: `status --level unit` with no words selects every
    check."""
    found = lane_jin_checks(environ)
    if words != [target] and found is not None and not found[1].get("unit"):
        return {"checks": []}
    return call(root, ["status", "--level", "unit", *(ccjin_selector(environ, root, target, "unit") or [target])])


def _none_at_level(root: Path, target: str, words: list[str], call) -> int:
    """The rc when words select no check at the run's level: 2 when they select none at any level either (a DIR
    with no jin.toml at or under it is a wrong DIR, not a pass), else 0 with the `no tests` line."""
    anywhere = call(root, ["status", *words])
    if (stop := _stop(anywhere)) is not None:
        return stop
    if not anywhere["checks"]:
        print(f"test-one: {target}: ccjin selects checks by the folder of their jin.toml, and {target} holds none "
              "at or under it", flush=True)
        return 2
    print(f"test-one: {target}: no tests", flush=True)
    return 0


def _stop(answer: dict) -> int | None:
    """The rc for an answer that selects nothing to run, after printing why: 1 for ccjin's error answer (a missing
    tool, a broken seam, a usage error, output that is not JSON), 2 for problems in a check file; else None."""
    if "error" in answer:
        detail = answer.get("reason") or answer.get("what") or answer.get("tool") or ""
        print(f"ccjin {answer.get('verb', '')}: {answer['error']}" + (f": {detail}" if detail else ""), flush=True)
        return 1
    if problems := answer.get("problems"):
        for p in problems:
            print(f"{p['file']}:{p['line']}:{p['col']}: {p['what']} ({p['fix']})", flush=True)
        return 2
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
