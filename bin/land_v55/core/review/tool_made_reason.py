# tool_made_reason: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def tool_made_reason(rec: dict, messages: list[str]) -> str | None:
    if rec.get("made_by") == "codeteam-land" and all(MADE_BY in message.splitlines() for message in messages):
        return "made by codeteam-land"
    return None
