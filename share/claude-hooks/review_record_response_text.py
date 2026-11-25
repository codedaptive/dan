"""The text of an Agent/Task tool_response, whichever shape the harness hands the hook.

It may be a string, a list of content blocks, or a dict with "content" (string or blocks) or "text".
"""


def response_text(tool_response) -> str:
    """The response's text; the non-empty parts of a list joined by newlines; "" for anything else."""
    if isinstance(tool_response, str):
        return tool_response
    if isinstance(tool_response, list):
        return "\n".join(t for t in map(response_text, tool_response) if t)
    if not isinstance(tool_response, dict):
        return ""
    if isinstance(tool_response.get("content"), (list, str)):
        return response_text(tool_response["content"])
    text = tool_response.get("text")
    return text if isinstance(text, str) else ""
