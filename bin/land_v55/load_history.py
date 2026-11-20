from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def load_history(rows: list[dict], name: str) -> str | None:
    """The commit of the newest earlier validation run (rows oldest first) at which test `name` passed: the run lists
    it as "pass", or does not list it and passed as a whole. A skipped run (SPEC v5.5 Stage 7 step 1) validated
    nothing, and a run that could not run (error, toolchain) says nothing, so both are passed over; "load", "fail" and
    "hung" are not a pass. None when there is none (SPEC v5.5 Stage 7 step 5, creator #7311: history first)."""
    for row in reversed(rows):
        if row.get("skipped") or row["result"] not in ("pass", "fail", "hung"):
            continue
        listed = next((test for test in row.get("tests", []) if test["name"] == name), None)
        if (listed["result"] if listed else row["result"]) == "pass":
            return row["commit"]
    return None
