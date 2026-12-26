import re
from pathlib import PurePath

_MAGIC = re.compile(r"^:(?:\([^)]*\)|[/!^]*:?)")
_SUBSTITUTION = re.compile(r"""\$\([^()`"'\\]*\)|\$\{[^${}`"'\\]*\}|`[^`"'\\]*`""")


def readable_name(word: str) -> str | None:
    """The last part of a write word, or None when it holds a variable or a substitution, or when the word holds a
    substitution whose end is unclear."""
    text = _SUBSTITUTION.sub("$", _MAGIC.sub("", word))
    name = PurePath(text).name
    return None if "$" in name or any(mark in text for mark in ("`", "$(", "${")) else name
