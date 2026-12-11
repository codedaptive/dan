"""split_blocks: cuts Markdown lines into the scrub's blocks (heading, table row, fence line, list item, paragraph,
blank line)."""
import re
from dataclasses import dataclass

LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+")
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^#{1,6}\s")
TABLE_ROW = re.compile(r"^\s*\|")
# Kinds whose hits drop the whole line; the others are split into sentences.
LINE_KINDS = ("heading", "table", "fence", "blank")


@dataclass
class Block:
    kind: str
    first: int  # 1-based line number of the block's first line
    lines: list[str]


def _single_line_kind(line: str, in_fence: bool) -> str | None:
    if in_fence or FENCE.match(line):
        return "fence"
    if not line.strip():
        return "blank"
    if HEADING.match(line):
        return "heading"
    if TABLE_ROW.match(line):
        return "table"
    return None


def _continues(block: Block, line: str) -> bool:
    if LIST_ITEM.match(line):
        return False
    if block.kind == "item":
        return line[:1].isspace()
    return block.kind == "paragraph"


def split_blocks(lines: list[str]) -> list[Block]:
    blocks: list[Block] = []
    in_fence = False
    for number, line in enumerate(lines, start=1):
        kind = _single_line_kind(line, in_fence)
        if FENCE.match(line):
            in_fence = not in_fence
        if kind:
            blocks.append(Block(kind, number, [line]))
        elif blocks and _continues(blocks[-1], line):
            blocks[-1].lines.append(line)
        else:
            blocks.append(Block("item" if LIST_ITEM.match(line) else "paragraph", number, [line]))
    return blocks
