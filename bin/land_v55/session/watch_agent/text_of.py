host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time


def text_of(content):
    """The text of a message's or a tool result's content: the string itself, or its text blocks joined."""
    if isinstance(content, str):
        return content
    return " ".join(block.get("text", "") for block in content or ()
                    if isinstance(block, dict) and block.get("type") == "text")
