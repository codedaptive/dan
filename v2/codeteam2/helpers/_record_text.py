"""_text: the text a transcript record's message carries, for helper_state and the first-prompt readers."""
from dan.model.records import TranscriptRecord


def _blocks_text(content) -> str:
    """String content as it is, or the text blocks of a content list joined by newlines."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(b["text"] for b in content
                     if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))


def _text(r: TranscriptRecord) -> str:
    """The text of a record's message content ("" when it has none, as a tool result's record has none)."""
    msg = r.get("message")
    return _blocks_text(msg.get("content")) if isinstance(msg, dict) else ""


def _blocks(r: TranscriptRecord, kind: str) -> list[dict]:
    """The content blocks of a record's message that are of type `kind`."""
    msg = r.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if not isinstance(content, list):
        return []
    return [b for b in content if isinstance(b, dict) and b.get("type") == kind]
