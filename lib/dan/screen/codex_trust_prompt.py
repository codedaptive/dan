import re

from .plain import bare

CHOICE = re.compile(r"› \d+\. ")


def codex_trust_prompt(text: str) -> bool:
    """True when the pane shows Codex's Hooks need review dialog with its choices."""
    lines = [bare(line) for line in text.splitlines()]
    titles = [i for i, line in enumerate(lines) if line == "Hooks need review"]
    return bool(titles) and any(CHOICE.match(line) for line in lines[titles[0] + 1:])
