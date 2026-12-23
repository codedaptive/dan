import re

from dan.failures.tool_owner import tool_owner


def refusal_tool(reason: str) -> str:
    return next((word for word in re.findall(r"\bcc\w+\b", reason) if tool_owner(word)), "ccdan")
