#!/usr/bin/env python3
"""PreToolUse and PostToolUse hook on Agent|Task: the three-try limit on change reviews
(SPEC-tatertot-stage4 §4.2).

Before a change-reviewer starts, its brief must name the unit (`Unit: <name>`); a unit whose own
reviews have FAILed three times, plus any `zone-tool grant <worktree> review <unit>`, is refused.
After it returns, its verdict is appended to the worktree's guard file (the one zone-tool grant
writes), and the lead is told when that FAIL closes the unit. `Review: join` and `Review: resume`
reviews are recorded but never counted or refused.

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
    from review_limit_closed import unit_closed
    from review_limit_guard_file import append_review
    from review_limit_guard_state import review_state
    from review_limit_response_text import response_text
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


def before(unit, review, paths):
    if review != "unit" or paths is None:
        return
    reviews, grants = review_state(paths[1], unit)
    if unit_closed(reviews, unit, grants):
        emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=(
            f"third FAIL on {unit}: return the findings to the coordinator; "
            f"`zone-tool grant {paths[0]} review {unit} --reason <why>` allows one more"))


def after(unit, review, text, paths):
    verdict = review_verdict(text)
    if verdict is None or unit is None or paths is None:
        return
    entry = {"unit": unit, "review": review, "verdict": verdict,
             "time": datetime.now().astimezone().isoformat(timespec="seconds")}
    if verdict == "FAIL":
        entry["findings"] = text
    reviews = append_review(paths[1], entry)
    if reviews is None or review != "unit" or verdict != "FAIL":
        return
    if unit_closed(reviews, unit, review_state(paths[1], unit)[1]):
        emit("PostToolUse", additionalContext=(
            f"Unit {unit} has had its third FAIL and is closed to further review: stop and return "
            f"its findings to the coordinator. The coordinator can allow one more review with "
            f"`zone-tool grant {paths[0]} review {unit} --reason <why>`."))


def main():
    hook = json.load(sys.stdin)
    tool_input = hook.get("tool_input") or {}
    if hook.get("tool_name") not in ("Agent", "Task") or tool_input.get("subagent_type") != "change-reviewer":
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
