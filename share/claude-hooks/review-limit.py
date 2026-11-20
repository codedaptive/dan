#!/usr/bin/env python3
"""PreToolUse and PostToolUse hook on Agent|Task: the three-try limit on change reviews
(SPEC-tatertot-stage4 §4.2).

Before a change-reviewer starts, its brief must name the unit (`Unit: <name>`). A counted review
of a unit with three counted FAILs runs only on an unused `zone-tool grant <worktree> review
<unit>`, which this hook then spends in the guard file; with none left, or when the spend cannot
be written, it is refused. After a foreground reviewer returns (a backgrounded one returns no
report, so nothing is recorded), its verdict, whether it is security-only, its findings and the
time are appended to the guard file (the one zone-tool grant writes), and the lead is told when
that FAIL closes the unit.
`Review: join` and `Review: resume` reviews, and FAILs with only security findings, are recorded
but never counted, refused or charged a grant.

A hook must never break the tool call: any unexpected error gives no output and exit 0.
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from review_limit_brief import review_brief
    from review_limit_counted_fails import counted_fails
    from review_limit_findings import review_findings
    from review_limit_gate import review_gate
    from review_limit_append_review import append_review
    from review_limit_response_text import response_text
    from review_limit_review_state import review_state
    from review_limit_security import security_only
    from review_limit_spend import spend_grant
    from review_limit_verdict import review_verdict
except Exception:
    # A broken sibling must never stop a review: the hook then does nothing.
    sys.exit(0)

GUARD_FILE = "codeteam-test-guards.json"
NEEDS_UNIT = ("A change-reviewer brief needs a line `Unit: <name>` naming the unit under review; "
              "add `Review: join` for a review after a join conflict or `Review: resume` on a "
              "resumed request.")


def emit(event, **fields):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, **fields}}))


def worktree_paths(cwd):
    """(worktree top, guard file) for the repository at cwd, or None outside a git repository."""
    git = subprocess.run(["git", "rev-parse", "--show-toplevel", "--absolute-git-dir"],
                         cwd=cwd, capture_output=True, text=True)
    lines = git.stdout.splitlines()
    if git.returncode != 0 or len(lines) != 2:
        return None
    return lines[0], Path(lines[1]) / GUARD_FILE


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def gate(unit, paths):
    """review_gate's answer for a counted review of unit, from the guard file."""
    reviews, grants, spent = review_state(paths[1], unit)
    return review_gate(counted_fails(reviews, unit), grants, spent)


def before(unit, review, paths):
    if review != "counted" or paths is None:
        return
    decision = gate(unit, paths)
    # A grant that cannot be spent (already spent, or the guard file unusable) is refused too.
    if decision == "refuse" or (decision == "spend" and not spend_grant(paths[1], unit, now())):
        emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=(
            f"third FAIL on {unit}: return the findings to the coordinator; "
            f"`zone-tool grant {paths[0]} review {unit} --reason <why>` allows one more. "
            "A review after a join conflict or on a resumed request is not refused: "
            "add `Review: join` or `Review: resume` to the brief"))


def after(unit, review, text, paths):
    verdict = review_verdict(text)
    if verdict is None or unit is None or paths is None:
        return
    failed = verdict == "FAIL"
    # A security finding's owner is the lane's name: CODETEAM_SESSION, as zone-guard.py reads it
    # (CODETEAM_ZONE is the lane's path, not its name); "?" outside a lane.
    owner = os.environ.get("CODETEAM_SESSION") or "?"
    entry = {"unit": unit, "review": review, "verdict": verdict,
             "security": failed and security_only(text),
             "findings": review_findings(text, owner) if failed else [], "time": now()}
    if append_review(paths[1], entry) is None or review != "counted" or not failed or entry["security"]:
        return
    if gate(unit, paths) == "refuse":
        emit("PostToolUse", additionalContext=(
            f"Unit {unit} is closed to further review: stop and return its findings to the "
            f"coordinator. The coordinator can allow one more review with "
            f"`zone-tool grant {paths[0]} review {unit} --reason <why>`."))


def main():
    hook = json.load(sys.stdin)
    tool_input = hook.get("tool_input") or {}
    if (hook.get("tool_name") not in ("Agent", "Task")
            or tool_input.get("subagent_type") != "change-reviewer"):
        return
    unit, review = review_brief(tool_input.get("prompt") or "")
    event = hook.get("hook_event_name")
    if event == "PreToolUse" and unit is None:
        # Refused before git is asked, so the brief is fixed even outside a git repository.
        emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=NEEDS_UNIT)
        return
    paths = worktree_paths(hook.get("cwd") or os.getcwd())
    if event == "PreToolUse":
        before(unit, review, paths)
    elif event == "PostToolUse":
        after(unit, review, response_text(hook.get("tool_response")), paths)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
