"""scrub_block: applies the scrub's rules to one block; returns its new lines and its drop notes."""
import re

from export_agents.find_drop_rule import find_drop_rule
from export_agents.load_scrub_rules import ScrubRules
from export_agents.rewrite_personas import rewrite_personas
from export_agents.rewrite_rulings import rewrite_rulings
from export_agents.split_blocks import LINE_KINDS, LIST_ITEM, Block
from export_agents.split_sentences import split_sentences
from export_agents.tracked_text import TrackedText

RULINGS_RULE = 5


def _prefix_and_content(block: Block) -> tuple[str, TrackedText]:
    """The first line's indent (and list marker) and the block's text, its lines joined by one space."""
    first = block.lines[0]
    if block.kind in LINE_KINDS:
        return "", TrackedText(first, [block.first] * len(first))
    head = LIST_ITEM.match(first) if block.kind == "item" else re.match(r"\s*", first)
    parts = [first[head.end():]] + [line.strip() for line in block.lines[1:]]
    pieces = [TrackedText(text, [block.first + i] * len(text)) for i, text in enumerate(parts) if text]
    return head[0], TrackedText.join(pieces)


def _dropped_item(block: Block, source: str, rules: ScrubRules) -> bool:
    head = LIST_ITEM.match(block.lines[0]) if block.kind == "item" else None
    return bool(head and not head[1] and head[2][:-1].isdigit()
                and int(head[2][:-1]) in rules.drop_items.get(source, []))


def scrub_block(block: Block, personas: dict[str, str | None], source: str,
                rules: ScrubRules) -> tuple[list[str], list[str]]:
    if _dropped_item(block, source, rules):
        return [], [f"{source}:{block.first}: rule {RULINGS_RULE}"]
    prefix, content = _prefix_and_content(block)
    original = content.text
    drops = [(line, RULINGS_RULE) for line in rewrite_rulings(content, rules)]
    rewrite_personas(content, personas, rules)
    pieces = [content] if block.kind in LINE_KINDS else split_sentences(content)
    kept = []
    for piece in pieces:
        rule = find_drop_rule(piece.text, personas, rules)
        if rule is None:
            kept.append(piece)
        else:
            drops.append((piece.line_at(0), rule))
    notes = [f"{source}:{line}: rule {rule}" for line, rule in sorted(drops)]
    if not notes and content.text == original:
        return block.lines, []
    if not kept:
        return [], notes
    return [prefix + TrackedText.join(kept).text], notes
