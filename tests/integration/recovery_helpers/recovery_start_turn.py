import json
from datetime import datetime, timezone


def recovery_start_turn(prompt: str, at: float, outcome: str = "complete") -> bytes:
    rows: list[dict[str, object]] = [
        {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": prompt}]}},
    ]
    if prompt.startswith("/seat-resume "):
        arguments = prompt.partition(" ")[2]
        seat = arguments.partition(" ")[0]
        rows = [
            {"type": "user", "isMeta": False, "message": {"role": "user", "content": (
                "<command-message>seat-resume</command-message>\n<command-name>/seat-resume</command-name>\n"
                f"<command-args>{arguments}</command-args>"
            )}},
            {"type": "user", "isMeta": True, "message": {"role": "user", "content": [{
                "type": "text", "text": (
                    f"Recover the current seat in this turn. The first argument alone identifies the seat: `{seat}`. "
                    f"The full input `{arguments}` may end with a delivery marker in brackets."
                ),
            }]}},
        ]
    if outcome == "complete":
        rows.append({"type": "system", "subtype": "turn_duration"})
    elif outcome in ("error", "error-local", "error-retry", "complete-local-error"):
        error: dict[str, object] = {
            "type": "assistant", "isApiErrorMessage": True,
            "message": {"role": "assistant", "content": [{"type": "text", "text": "API Error"}]},
        }
        reply: dict[str, object] = {"type": "assistant", "message": {"role": "assistant", "content": "recovered"}}
        local: dict[str, object] = {
            "type": "user", "message": {"role": "user", "content": "<command-name>/clear</command-name>"},
        }
        completed: dict[str, object] = {"type": "system", "subtype": "turn_duration"}
        if outcome == "complete-local-error":
            rows.extend([reply, completed, local, error])
        else:
            rows.append(error)
            if outcome == "error-local":
                rows.extend([local, {"type": "assistant", "message": {
                    "role": "assistant", "model": "<synthetic>", "content": "local command output",
                }}, completed])
            elif outcome == "error-retry":
                rows.extend([reply, completed])
    elif outcome == "abort":
        rows.append({"type": "user", "message": {"role": "user", "content": "[Request interrupted by user]"}})
    else:
        assert outcome == "unfinished"
    for offset, row in enumerate(rows):
        row["timestamp"] = datetime.fromtimestamp(at + (0 if row.get("isMeta") else offset), timezone.utc).isoformat()
    return b"".join((json.dumps(row) + "\n").encode() for row in rows)
