import json

from dan.paths.program_name import program_name


def deny(ctx, what):
    reason = (f"Refused: {what}. That is, or may be, the harness ({program_name('codeteam')}, the agent catalog, role files, Claude and herdr "
              f"settings), not your team's product. Don't change it, propose changes to it, or ask about it. If it "
              f"is wrong or missing, write one line in your status saying what, and carry on with the product. If it "
              f"truly blocks the product, say so in one line to your orchestrator, who sends one REQUEST to creator "
              f"with what is wrong, the evidence and the cost; creator lists it for the product's owner, and only what "
              f"the owner approves is acted on.")
    ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    raise SystemExit(0)
