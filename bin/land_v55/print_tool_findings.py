"""print_tool_findings: the tool check's lines for a recorded report (cmd_tool_check's _record)."""
from __future__ import annotations


def print_tool_findings(report: dict, rules: str) -> None:
    """Print each error finding as `<path>:<line> Reason: <rule> <what> (<kind>)` (`<path> Reason: ...` when its line
    is null), then each rule that covers nothing as `<rules> Reason: <rule> covers nothing (rule-file)`."""
    # The recorder has checked the report: findings is a list of objects, each error one with its fields, and
    # covers_nothing: absent or null lists no rule; otherwise a list of objects each with a str rule.
    for f in report["findings"]:
        if f.get("severity") == "error":
            where = f["path"] if f["line"] is None else f"{f['path']}:{f['line']}"
            print(f"{where} Reason: {f['rule']} {f['what']} ({f['kind']})")
    for entry in report.get("covers_nothing") or []:
        print(f"{rules} Reason: {entry['rule']} covers nothing (rule-file)")
