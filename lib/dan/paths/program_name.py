from __future__ import annotations


def program_name(tool: str) -> str:
    if tool == "codeteam":
        return "ccdan"
    if tool == "codeteam2":
        return "ccdan loop"
    prefix, _, suffix = tool.partition("-")
    if prefix == "codeteam" and suffix:
        return f"ccdan {suffix}"
    if not tool:
        raise ValueError("empty program name")
    return tool
