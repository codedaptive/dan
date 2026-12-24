"""A Dan hook's stdout in the form Codex 0.179.0 accepts for the event."""
import json

CONTEXT_EVENTS = frozenset({"SessionStart", "SubagentStart", "UserPromptSubmit", "PostToolUse"})


def _codex_form(event: str, answer: dict) -> dict:
    specific = dict(answer.pop("hookSpecificOutput", {}))
    if "permissionDecision" in answer:
        decision = {"hookEventName": event, "permissionDecision": answer.pop("permissionDecision")}
        if answer.get("reason"):
            decision["permissionDecisionReason"] = answer.pop("reason")
        specific = {**decision, **specific}
    if "updatedInput" in specific:
        specific.setdefault("permissionDecision", "allow")
    return {**answer, "hookSpecificOutput": specific} if specific else answer


def codex_answer(event: str, stdout: str) -> str:
    text = stdout.strip()
    if not text:
        return ""
    try:
        answer = json.loads(text)
    except json.JSONDecodeError:
        answer = None
    if isinstance(answer, dict):
        return json.dumps(_codex_form(event, answer))
    if event in CONTEXT_EVENTS:
        return json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}})
    return ""
