from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

FAILED = ("fail", "hung")


def sort_failures(team: Team, a: dict, C: str, row: dict) -> list[str]:
    """Sort the failed tests of validation run `row` at C, before it is recorded, into load failures and real failures
    (SPEC v5.5 Stage 7 step 5, creator #7311). Rule 1, history first: a test that passed at an earlier validated
    commit P, where no change P..C touches it, is a load failure. Rule 2, for the rest, after every rule-1 check: one
    rerun alone, a pass making it a load failure; a failure again, or no way to rerun, makes it real. A load failure's
    result becomes "load" and its line goes to the log (with rule 4's request at its third); a real one is logged and
    left as it was, to be filed as before. Rule 3: a run whose every failure is a load failure counts as passed. The
    name "suite" (the run failed and named no test) is never sorted. Returns the load failures' names."""
    when, rows = host.now(), host.validation_rows(team)
    tree = a["path"] if a.get("local") else team.repo
    loads, rest = [], []
    for test in (test for test in row["tests"] if test["result"] in FAILED and test["name"] != "suite"):
        P = host.load_history(rows, test["name"])
        files = host.changed_since(team, P, C) if P else None
        if files is not None and not host.touches_test(team, tree, test["name"], files):
            loads.append(_load(team, a, C, row, test, P, when))
        else:
            rest.append(test)
    for test in rest:
        again = host.rerun_alone(team, a, C, test["name"])
        if again == "pass":
            loads.append(_load(team, a, C, row, test, None, when))
            continue
        how = "could not be run again alone" if again is None else "failed again alone"
        host.append_load_log(team, {
            "time": when, "kind": "real failure", "rule": 2, "commit": C, "test": test["name"],
            "zone": host.validation_zone(team, test["name"]),
            "reason": f"rule 2: it {how}, so it is a real failure, filed as before "
                      f"(SPEC v5.5 Stage 7 step 5, creator #7311)"})
    if loads and row["result"] in FAILED and not any(test["result"] in FAILED for test in row["tests"]):
        row["result"], row["counted_as_passed"] = "pass", True
        host.append_load_log(team, {
            "time": when, "kind": "run counted as passed", "rule": 3, "commit": C, "tests": loads,
            "reason": "rule 3: every failure of the run is a load failure, so it counts as passed and holds no "
                      "promote (SPEC v5.5 Stage 7 step 5, creator #7311)"})
    return loads


def _load(team: Team, a: dict, C: str, row: dict, test: dict, P: str | None, when: str) -> str:
    """Mark one test a load failure by rule 1 (P, where it last passed) or rule 2 (P None), log it, and send rule 4's
    request when this is its third; its name."""
    name, rule = test["name"], 1 if P else 2
    test["result"], test["load_rule"] = "load", rule
    count = 1 + sum(line["kind"] == "load failure" and line.get("test") == name for line in host.load_log_rows(team))
    why = (f"it passed at {P[:10]} and no landing since touched it or the code it covers" if P
           else "it passed when run again alone")
    host.append_load_log(team, {
        "time": when, "kind": "load failure", "rule": rule, "commit": C, "test": name,
        "zone": host.validation_zone(team, name), "run_seconds": row.get("seconds"),
        "test_seconds": test.get("seconds"), "load_average": host.load_average(a), "passed_at": P,
        "load_failures": count,
        "reason": f"rule {rule}: {why}, so it is a load failure: nothing filed (SPEC v5.5 Stage 7 step 5, "
                  f"creator #7311)"})
    host.load_fix_request(team, name, C, when)
    return name
