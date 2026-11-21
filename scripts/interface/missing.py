"""The items a lane's interface document promises that the code no longer has."""
import re

ITEM = re.compile(r"- `(.+)`")


def missing(doc_text: str, sections: dict[str, list[str]]) -> list[str]:
    """"<section>: <item>" for each bullet of doc_text (as render writes it) not in sections now, in doc order.
    Items the code has and the doc lacks are not reported: the freeze guards what others rely on, not growth."""
    now = {section: set(items) for section, items in sections.items()}
    found, section = [], None
    for line in doc_text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif section is not None and (match := ITEM.fullmatch(line)) and match[1] not in now.get(section, set()):
            found.append(f"{section}: {match[1]}")
    return found
