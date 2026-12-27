from __future__ import annotations

import hashlib
import re
import shlex

from dan.landing.shared.commands import now
from dan.landing.validation.changes import changed_since, load_history, touches_test
from dan.landing.validation.check import check_at
from dan.landing.validation.findings import validation_zone
from dan.landing.validation.history import validation_rows
from dan.landing.validation.log import append_load_log, load_fix_request, load_log_rows
from dan.landing.validation.tier import ssh, tier_host
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def rerun_alone(ports: LandingPorts, team: Team, a: dict, C: str, name: str) -> str | None:
    """Run validation test `name` once more, alone, at C on tier a (SPEC v5.5 Stage 7 step 5, creator #7311: else one
    rerun), into a log of its own so C's kept log stays. A steps tier reruns its suite with --only, so `name` is a
    step (today a folder step, "<group> tests (<folder>)") run alone after the suite; a tier with a `rerun` template
    runs it with {test} filled in; any other tier cannot rerun it alone. Returns "pass", "fail" or "hung"; None when
    `name` could not be run again (no way for this tier, or the run gave error or toolchain)."""
    test = shlex.quote(name)
    if a.get("steps"):
        suite = f"{a['suite']} --only {test}"
    elif a.get("rerun"):
        suite = a["rerun"].replace("{test}", test)
    else:
        return None
    log = f"{C}.rerun-{hashlib.sha1(name.encode()).hexdigest()[:8]}"
    result = check_at(ports, team, a, C, "validation", suite=suite, log=log)["result"]
    return result if result in ("pass", "fail", "hung") else None


def load_average(ports: LandingPorts, a: dict) -> float | None:
    """The one-minute load average of the machine tier a runs on, logged with each load failure (SPEC v5.5 Stage 7
    step 5, creator #7311): os.getloadavg on a local tier, /proc/loadavg on a wsl tier, sysctl vm.loadavg on a mac
    tier; None when it cannot be read."""
    if a.get("local"):
        try:
            return ports.local_load()
        except OSError:
            return None
    try:
        r = ssh(ports, a, "cat /proc/loadavg" if tier_host(ports, a) else "sysctl -n vm.loadavg", timeout=60)
    except (OSError, ProcessError):
        return None
    # sysctl prints "{ 1.23 1.10 1.00 }" and /proc/loadavg "0.52 0.58 0.59 1/389 12345": the first number is the
    # one-minute average in both.
    first = re.search(r"\d+(?:\.\d+)?", r.stdout) if r.returncode == 0 else None
    return float(first[0]) if first else None


FAILED = ("fail", "hung")


def sort_failures(ports: LandingPorts, team: Team, a: dict, C: str, row: dict) -> list[str]:
    """Sort the failed tests of validation run `row` at C, before it is recorded, into load failures and real failures
    (SPEC v5.5 Stage 7 step 5, creator #7311). Rule 1, history first: a test that passed at an earlier validated
    commit P, where no change P..C touches it, is a load failure. Rule 2, for the rest, after every rule-1 check: one
    rerun alone, a pass making it a load failure; a failure again, or no way to rerun, makes it real. A load failure's
    result becomes "load" and its line goes to the log (with rule 4's request at its third); a real one is logged and
    left as it was, to be filed as before. Rule 3: a run whose every failure is a load failure counts as passed. The
    name "suite" (the run failed and named no test) is never sorted. Returns the load failures' names."""
    when, rows = now(ports), validation_rows(ports, team)
    tree = a["path"] if a.get("local") else team.repo
    loads, rest = [], []
    for test in (test for test in row["tests"] if test["result"] in FAILED and test["name"] != "suite"):
        P = load_history(rows, test["name"])
        files = changed_since(ports, team, P, C) if P else None
        if files is not None and not touches_test(ports, team, tree, test["name"], files):
            loads.append(_load(ports, team, a, C, row, test, P, when))
        else:
            rest.append(test)
    for test in rest:
        again = rerun_alone(ports, team, a, C, test["name"])
        if again == "pass":
            loads.append(_load(ports, team, a, C, row, test, None, when))
            continue
        how = "could not be run again alone" if again is None else "failed again alone"
        append_load_log(
            ports,
            team,
            {
                "time": when,
                "kind": "real failure",
                "rule": 2,
                "commit": C,
                "test": test["name"],
                "zone": validation_zone(ports, team, test["name"]),
                "reason": f"rule 2: it {how}, so it is a real failure, filed as before "
                f"(SPEC v5.5 validation run step 5, creator #7311)",
            },
        )
    if loads and row["result"] in FAILED and not any(test["result"] in FAILED for test in row["tests"]):
        row["result"], row["counted_as_passed"] = "pass", True
        append_load_log(
            ports,
            team,
            {
                "time": when,
                "kind": "run counted as passed",
                "rule": 3,
                "commit": C,
                "tests": loads,
                "reason": "rule 3: every failure of the run is a load failure, so it counts as passed and holds no "
                "promote (SPEC v5.5 validation run step 5, creator #7311)",
            },
        )
    return loads


def _load(ports: LandingPorts, team: Team, a: dict, C: str, row: dict, test: dict, P: str | None, when: str) -> str:
    """Mark one test a load failure by rule 1 (P, where it last passed) or rule 2 (P None), log it, and send rule 4's
    request when this is its third; its name."""
    name, rule = test["name"], 1 if P else 2
    test["result"], test["load_rule"] = "load", rule
    count = 1 + sum(line["kind"] == "load failure" and line.get("test") == name for line in load_log_rows(ports, team))
    why = (
        f"it passed at {P[:10]} and no landing since touched it or the code it covers"
        if P
        else "it passed when run again alone"
    )
    append_load_log(
        ports,
        team,
        {
            "time": when,
            "kind": "load failure",
            "rule": rule,
            "commit": C,
            "test": name,
            "zone": validation_zone(ports, team, name),
            "run_seconds": row.get("seconds"),
            "test_seconds": test.get("seconds"),
            "load_average": load_average(ports, a),
            "passed_at": P,
            "load_failures": count,
            "reason": f"rule {rule}: {why}, so it is a load failure: nothing filed (SPEC v5.5 validation run step 5, "
            f"creator #7311)",
        },
    )
    load_fix_request(ports, team, name, C, when)
    return name
