"""scrub_doc: scrubs a skill or command file: its body and its front-matter description; the other front-matter lines
are kept as written."""
import re

from export_agents.scrub_at import scrub_at

FRONT = re.compile(r"---\n(.*?)(\n---\n\n?)(.*)", re.S)


def scrub_doc(text: str, personas: dict[str, str | None], source: str) -> tuple[str, list[str]]:
    """Returns the scrubbed file and its drop notes. A file with no front matter is scrubbed whole."""
    m = FRONT.match(text)
    if not m:
        return scrub_at(text, personas, source, 1)
    head, notes = [], []
    for n, line in enumerate(m.group(1).split("\n"), 2):
        key, _, value = line.partition(":")
        if key == "description" and value.strip():
            value, found = scrub_at(value.strip(), personas, source, n)
            notes += found
            line = f"description: {value.strip()}"
        head.append(line)
    body, found = scrub_at(m.group(3), personas, source, text[:m.start(3)].count("\n") + 1)
    return "---\n" + "\n".join(head) + m.group(2) + body, notes + found
