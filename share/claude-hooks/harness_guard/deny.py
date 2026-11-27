import json
import sys


def deny(what):
    reason = (f"Refused: {what}. That is, or may be, the harness (codeteam, the agent catalog, role files, Claude and herdr "
              f"settings), not your team's product. Don't change it, propose changes to it, or ask about it. If it "
              f"is wrong or missing, write one line in your status saying what, and carry on with the product. If it "
              f"truly blocks the product, say so in one line to your orchestrator, who sends a setup problem to "
              f"creator, a bug in codeteam-jj's tools to Orc-Codeteam-jj, and a change to a stage, gate, lane "
              f"cut or check rule to Orc-Codeteam, who brings it to Bob.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)
