#!/usr/bin/env python3
"""PostToolUse hook on Agent|Task: records each review's verdict and findings (SPEC-tatertot-stage4 §4.2).

When a change-reviewer or a spec-guard-check returns, its unit (`Unit: <name>` in the brief), its
review kind (`Review: join|resume`, else counted), its verdict and its findings go to
zone-tool's record_review, which appends them to the worktree's guard file. The findings' owner is
the lane's codeteam session ($CODETEAM_SESSION, "?" outside one) and their work order the
worktree's folder name. A FAIL records all its findings; any other verdict records only its
security-kind findings, since a security finding is recorded whatever the verdict. A return with
no verdict, or a folder outside git, records nothing.

A guard file record_review cannot read is never overwritten: the lead is told the review was not
recorded. A hook must never break the tool call: any other unexpected error gives no output and exit 0.
"""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from review_record_brief import review_brief
    from review_record_findings import review_findings
    from review_record_response_text import response_text
    from review_record_verdict import review_verdict
except Exception:
    # A broken sibling must never break the tool call: the hook then records nothing.
    sys.exit(0)

REVIEWERS = ("change-reviewer", "spec-guard-check")


def zone_tool():
    """bin/zone-tool of this checkout, loaded as a module (as land loads it)."""
    loader = importlib.machinery.SourceFileLoader(
        "zone_tool", str(Path(__file__).resolve().parents[2] / "bin/zone-tool"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("zone_tool", loader))
    loader.exec_module(module)
    return module


def main():
    hook = json.load(sys.stdin)
    tool_input = hook.get("tool_input") or {}
    reviewer = tool_input.get("subagent_type")
    if reviewer not in REVIEWERS:
        return
    text = response_text(hook.get("tool_response"))
    verdict = review_verdict(text, reviewer)
    if verdict is None:
        return
    folder = hook.get("cwd") or os.getcwd()
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=folder,
                         capture_output=True, text=True)
    if top.returncode != 0:
        return
    unit, review = review_brief(tool_input.get("prompt") or "")
    entry = {"unit": unit, "review": review, "verdict": verdict,
             "findings": [finding for finding in review_findings(text, reviewer)
                          if verdict == "FAIL" or finding["kind"] == "security"]}
    record_review = zone_tool().record_review
    try:
        record_review(folder, entry, zone=os.environ.get("CODETEAM_SESSION") or "?",
                      wo=Path(top.stdout.strip()).name)
    except Exception as error:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse", "additionalContext": f"review not recorded: {error}"}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
