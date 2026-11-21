"""turn_stats: the output and context tokens of each turn in transcript records."""
from ._blocks import _blocks
from ._compaction import _compaction
from ._message import _message


def _starts_turn(rec):
    """Whether a record opens a turn: a user record with anything beside tool results (a prompt, or text sent along
    with them). Tool results alone are user records inside the turn whose tool calls they answer, and so are
    isMeta records: Claude Code writes one mid-turn when a skill loads, carrying the skill's text."""
    blocks = _blocks(rec)
    return (rec.get("type") == "user" and not rec.get("isMeta")
            and not (blocks and all(b.get("type") == "tool_result" for b in blocks)))


def _count_reply(turn, message, seen):
    """Adds an assistant message's output tokens to its turn and makes its context the turn's, once per message id:
    Claude Code writes each content block of a reply as a record of its own, each with the whole reply's usage."""
    usage = message.get("usage")
    if not usage or message.get("id") in seen:
        return
    seen.add(message.get("id"))
    turn["output"] += usage.get("output_tokens") or 0
    turn["context"] = sum(usage.get(k) or 0
                          for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def turn_stats(records):
    """The turns in the records, oldest first, each {"output": tokens, "context": tokens}, with a compaction as
    {"compacted": True} where it fell; the last 12 entries bound the focus sparkline to recent activity. A turn is
    listed from its first assistant record, so a
    prompt nothing answered (a compaction's summary, a local command) adds none, and the records before the first
    prompt are the turn the tail began inside, its earlier output unseen. Context is input + cache read + cache
    creation of the turn's last usage, 0 while it has none. Replies of model <synthetic> are passed over: Claude Code
    writes one on an API error with all-zero usage, which would read as an emptied context and a turn of no output,
    so a turn they alone answered is not listed."""
    entries, seen, turn = [], set(), None
    for rec in records:
        if _compaction(rec):
            entries.append({"compacted": True})
            turn = None
        elif _starts_turn(rec):
            turn = None
        elif rec.get("type") == "assistant" and _message(rec).get("model") != "<synthetic>":
            if turn is None:
                turn = {"output": 0, "context": 0}
                entries.append(turn)
            _count_reply(turn, _message(rec), seen)
    return entries[-12:]
