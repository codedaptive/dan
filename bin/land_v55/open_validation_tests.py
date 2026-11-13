from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def open_validation_tests(team: Team) -> list[str]:
    return list(dict.fromkeys(fix["test"] for fix in host.all_findings(team)
                              if fix["state"] == "open" and fix.get("by") == "validation"))
