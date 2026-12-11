"""scrub_text: removes private names, paths and rulings from a catalog Markdown text and rewords its personas, owner
and jargon (rules 1-7, scrub_rules.toml), returning the text and one note per piece dropped."""
from export_agents.load_scrub_rules import load_scrub_rules
from export_agents.scrub_block import scrub_block
from export_agents.split_blocks import split_blocks


def scrub_text(text: str, personas: dict[str, str | None], source: str = "") -> tuple[str, list[str]]:
    """Returns the scrubbed text and one drop note per piece removed: "<source>:<line>: rule <n>". A note never
    quotes the text. A block no rule touches is kept byte for byte."""
    rules = load_scrub_rules()
    out: list[str] = []
    notes: list[str] = []
    removed_last = False
    for block in split_blocks(text.split("\n")):
        lines, block_notes = scrub_block(block, personas, source, rules)
        notes += block_notes
        # A blank line left doubled (or leading) by a removed block goes with it.
        if block.kind == "blank" and removed_last and (not out or not out[-1].strip()):
            continue
        out += lines
        removed_last = not lines
    return "\n".join(out), notes
