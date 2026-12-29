import re

from .plain import bare

DIALOGS = (
    ("Hooks need review", re.compile(r"› \d+\. ")),
    ("Folder access", re.compile(r"Trust this folder\?(?: |$)|› 1\. Trust and continue$")),
)


def codex_trust_prompt(text: str) -> bool:
    """True when the pane shows Codex's Hooks need review dialog with its choices, or its Folder access
    dialog with the trust question or the Trust and continue row."""
    lines = [bare(line) for line in text.splitlines()]
    return any(
        title in lines and any(row.match(line) for line in lines[lines.index(title) + 1:])
        for title, row in DIALOGS
    )
