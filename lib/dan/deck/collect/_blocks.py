"""_blocks: an assistant record's content blocks."""
from ._message import _message


def _blocks(rec):
    content = _message(rec).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
