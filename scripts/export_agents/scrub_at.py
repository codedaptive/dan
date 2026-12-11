"""scrub_at: scrub_text over a piece of a catalog file, so its drop notes carry the piece's line in that file."""
from export_agents.scrub_text import scrub_text


def scrub_at(text: str, personas: dict[str, str | None], source: str, line: int) -> tuple[str, list[str]]:
    """Scrubs text that starts on `line` of `source`. Blank lines stand in for the lines above it, so scrub_text's
    line numbers are the file's; they are removed from the result."""
    scrubbed, notes = scrub_text("\n" * (line - 1) + text, personas, source)
    return scrubbed.lstrip("\n"), notes
