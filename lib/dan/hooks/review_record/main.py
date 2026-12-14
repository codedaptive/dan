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
import json
from pathlib import Path


from dan.hooks.review_record.brief import review_brief
from dan.hooks.review_record.findings import review_findings
from dan.hooks.review_record.response_text import response_text
from dan.hooks.review_record.verdict import review_verdict

REVIEWERS = ("change-reviewer", "spec-guard-check")


def main(ctx):
    hook = json.load(ctx.stdin)
    tool_input = hook.get("tool_input") or {}
    reviewer = tool_input.get("subagent_type")
    if reviewer not in REVIEWERS:
        return
    text = response_text(hook.get("tool_response"))
    verdict = review_verdict(text, reviewer)
    if verdict is None:
        return
    folder = hook.get("cwd") or ctx.cwd
    from dan.model.errors import GitError
    try:
        top = ctx.ports.git.root(folder)
    except GitError:
        return
    unit, review = review_brief(tool_input.get("prompt") or "")
    entry = {"unit": unit, "review": review, "verdict": verdict,
             "findings": [finding for finding in review_findings(text, reviewer)
                          if verdict == "FAIL" or finding["kind"] == "security"]}
    # The entry silently drops a broken zone import. Only a failed write alerts the lead.
    from dan.zone.record_review import record_review
    try:
        record_review(folder, entry, zone=ctx.env.get("CODETEAM_SESSION") or "?", wo=Path(top.strip()).name,
                      ports=ctx.ports)
    except Exception as error:
        ctx.output(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse", "additionalContext": f"review not recorded: {error}"}}))
