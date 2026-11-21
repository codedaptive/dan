"""Whether a prompt's text carries a message's header."""
from collections.abc import Mapping
import re

from .constants import PASTED_OPEN
from .prompt_header import prompt_header


def prompt_names(text: str, m: Mapping[str, object]) -> bool:
    """Match the exact message header at a line start, optionally after `[codeteam] `, in bare or pasted text.
    Mid-line citations do not match; a body line copying the header does (DECISIONS 193)."""
    text = text.lstrip()
    pasted = PASTED_OPEN.match(text)
    if pasted:
        text = text[pasted.end():]
    return re.search(r"^(?:\[codeteam\] )?" + re.escape(prompt_header(m)), text, re.MULTILINE) is not None
