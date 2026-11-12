from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def failing_names(tests: list[dict]) -> set[str]:
    return {test["name"] for test in tests if test["result"] in ("fail", "hung")}
