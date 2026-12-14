"""recent_tools: the last tool uses in transcript records, each with a summary of its input."""
from itertools import islice

from ._blocks import _blocks


def recent_tools(records: list[dict], n: int = 5) -> list[dict]:
    """Tool calls in record/block order, with name and an input summary of up to 60 characters. Positive n stops a
    newest-first walk after n calls; n <= 0 walks all calls and applies the slice [-n:]."""
    walk = reversed if n > 0 else iter
    blocks = (block for rec in walk(records) if rec.get("type") == "assistant"
              for block in walk(_blocks(rec)) if block.get("type") == "tool_use")
    calls = []
    for block in islice(blocks, n) if n > 0 else blocks:
        given = block.get("input") or {}
        calls.append({"name": block.get("name"), "summary": next(
            (str(given[k])[:60] for k in ("command", "file_path", "description", "pattern") if given.get(k)), "")})
    return calls[::-1] if n > 0 else calls[-n:]
