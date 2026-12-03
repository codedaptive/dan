host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time


def _blocks(record):
    content = (record.get("message") or {}).get("content")
    return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []


def tool_calls(entries):
    """The tool calls in a transcript's records as (record, tool_use block), in order, and {tool_use id: its result's
    text}. Each content block is a line of its own, so a call and its result are matched by id across lines."""
    uses = [(record, block) for record in entries if record.get("type") == "assistant"
            for block in _blocks(record) if block.get("type") == "tool_use"]
    results = {block.get("tool_use_id"): host.text_of(block.get("content")) for record in entries
               if record.get("type") == "user" for block in _blocks(record) if block.get("type") == "tool_result"}
    return uses, results
