"""failing_entries: which G7 failure entries fail again in another run's failure entries, compared by test (SPEC v5.5
§11 "Where these runs happen": "a G7 failure fails on the base too when the same test fails in the base's run")."""
from __future__ import annotations


def failing_entries(entries: list[dict], run: list[dict]) -> list[dict]:
    """The entries ({"step", "check", "tests"}, as g7_test_failures gives them) that fail in run, a run's failure
    entries: an entry with tests when each of its tests fails in run under the same step; one with no tests by its
    check when it has one (run holds that check under the same step), else by its step (run holds any failure of that
    step). A step run fails whole (check None, tests []) names no test, so it fails no entry that names tests."""
    failed = ({(r["step"], "step") for r in run} | {(r["step"], "check", r["check"]) for r in run}
              | {(r["step"], "test", test) for r in run for test in r["tests"]})
    return [entry for entry in entries if failed.issuperset(_keys(entry))]


def _keys(entry: dict) -> set[tuple]:
    if entry["tests"]:
        return {(entry["step"], "test", test) for test in entry["tests"]}
    if entry["check"] is not None:
        return {(entry["step"], "check", entry["check"])}
    return {(entry["step"], "step")}
