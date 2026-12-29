import re

from dan.timefmt.floor_tenths import floor_tenths
from dan.timefmt.intervals import test_run_s


def queue_fields(result: dict) -> dict:
    """A step result's "queued" (its build-queue wait, D433), "ran" (zone-tool's run, R-26), "build" (the build
    within that run, D585), and "start" and "end" (epoch seconds, D564), each only when the result has it; a value
    of 0 is kept. stage2_record's rows carry them all."""
    return {key: result[key] for key in ("queued", "ran", "build", "start", "end", "verdict")
            if result.get(key) is not None}


def stage2_record(results: list[dict], group: str | None = None) -> list[dict]:
    """A step the machine stopped is recorded by what stopped it, "disk" or "cache", not "fail" (Orc-Moot #4108 and
    #4125, D402 and D406). A step that waited for the build queue carries that wait as "queued", which its
    "seconds" include (D433), and a step whose zone-tool output gives its run carries it as "ran" (R-26) and the
    build within that run as "build" (D585); its "start" and "end" place that run on the clock (D564). Each row
    carries its batch as "group" ("compile", "unit" or "integration") when one is given, so a zone's unit run and
    its integration run of the same folders read as two batches, not one step run twice (D486). A step whose output
    named test records carries their paths as "records", which the landing copies into land/ (keep_stage2_records,
    D554)."""
    return [{"step": result["name"], "result": result.get("stopped_by") or result["outcome"].lower(),
             "seconds": result["seconds"]} | queue_fields(result)
            | ({"slot_stopped": True} if result.get("slot_stopped") else {})
            | ({"records": result["records"]} if result.get("records") else {})
            | ({"group": group} if group is not None else {}) for result in results]


SLOW_TESTS_LIMIT_S = 900        # R-26: a landing's tests may run 15 minutes, waits excluded


def step_run_seconds(row: dict) -> float:
    """A step's run time (R-35): its own run as zone-tool gave it ("ran"), else its seconds less its build-queue
    wait; less its build either way, never below 0. A row without "build" counts its whole run (D585)."""
    build = row.get("build") or 0
    if "ran" in row:
        return max(0.0, row["ran"] - build)
    return max(0.0, row["seconds"] - (row.get("queued") or 0) - build)


ZONE_TEST_PREFIXES = ("tests ", "rits ")     # a zone's test step; a calling zone's RIT step (codeteam_rit_steps)


def is_test_step(name: str) -> bool:
    """True for a zone's test step ("tests <zone> (...)"), a calling zone's RIT step ("rits <zone> (...)", D491) or
    a repo test folder ("unit tests (tests/unit)") (R-26; RIT steps since Orc-Codeteam-jj #4501, D521)."""
    return name.startswith(ZONE_TEST_PREFIXES) or re.fullmatch(r"\S+ tests \(.+\)", name) is not None


def slow_tests_flag(rows: list[dict], *, raw: bool = False) -> dict | None:
    """The flag when the test steps ran over SLOW_TESTS_LIMIT_S, with every test step slowest first; else None
    (R-26). Their run time is the union of their run intervals (test_run_s, D564): steps side by side count once and
    serial steps add. Takes rows naming their step as "step" or "name". A step's build is not counted
    (step_run_seconds); a row that carries it shows it apart as "build_s" (D585). The limit comparison and the
    reported times are floored to tenths. raw leaves the total and every step's times unrounded, for a caller that
    hands the flag to report_slow_tests."""
    total = test_run_s(rows, is_test_step, step_run_seconds)
    if floor_tenths(total) <= SLOW_TESTS_LIMIT_S:
        return None
    tests = [(row.get("step") or row.get("name"), row) for row in rows]
    steps = [{"step": name, "run_s": step_run_seconds(row), "queued_s": row.get("queued") or 0}
             | ({"build_s": row["build"]} if "build" in row else {})
             for name, row in tests if is_test_step(name)]
    flag = {"total_s": total, "limit_s": SLOW_TESTS_LIMIT_S,
            "steps": sorted(steps, key=lambda step: -step["run_s"])}
    return flag if raw else reported_flag(flag)


def reported_flag(flag: dict) -> dict:
    """The flag as a report shows it, its total and its steps' times floored to tenths."""
    steps = [step | {key: floor_tenths(step[key]) for key in ("run_s", "queued_s", "build_s") if key in step}
             for step in flag["steps"]]
    return flag | {"total_s": floor_tenths(flag["total_s"]), "steps": steps}


def slowest_steps(steps: list[dict]) -> str:
    """The three slowest test steps with their run minutes, for the slow-tests texts (R-26)."""
    return ", ".join(f"{s['step']} {s['run_s'] / 60:.1f} min" for s in steps[:3])


def slow_tests_note(head: str, stage_label: str, flag: dict, followup: str) -> str:
    """The orchestrator's NOTE that a landing's tests ran over the limit (R-26)."""
    return (f"SLOW TESTS {head}: {stage_label} ran {flag['total_s'] / 60:.1f} min of run time (waits "
            f"excluded, steps side by side counted once; R-35 limit 15); slowest: {slowest_steps(flag['steps'])}; "
            f"{followup}; a flag, not a hold.")
