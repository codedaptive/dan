"""The text of an Agent/Task tool_response, whichever shape the harness hands the hook.

It may be a string, a list of content blocks, or a dict with "content" (string or blocks) or "text".
A foreground agent that reports through SubagentHandback leaves only a pointer in "content"; its
report is "handbackReport"."text", which is read first. A backgrounded call's response
("status": "async_launched") holds no report and reads as "".
"""


def response_text(tool_response) -> str:
    """The response's text; the non-empty parts of a list joined by newlines; "" for anything else."""
    if isinstance(tool_response, str):
        return tool_response
    if isinstance(tool_response, list):
        return "\n".join(t for t in map(response_text, tool_response) if t)
    if not isinstance(tool_response, dict):
        return ""
    handback = tool_response.get("handbackReport")
    if isinstance(handback, dict) and isinstance(handback.get("text"), str):
        return handback["text"]
    if isinstance(tool_response.get("content"), (list, str)):
        return response_text(tool_response["content"])
    text = tool_response.get("text")
    return text if isinstance(text, str) else ""
