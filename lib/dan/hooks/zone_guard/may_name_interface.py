import re
from pathlib import PurePath

from dan.hooks.zone_guard.glob_chars import GLOB_CHARS

_MAGIC = re.compile(r"^:(?:\([^)]*\)|[/!^]*:?)")
_SUBSTITUTION = re.compile(r"""\$\([^()`"'\\]*\)|\$\{[^${}`"'\\]*\}|`[^`"'\\]*`""")


def may_name_interface(word: str) -> bool:
    """Whether the last part of a write word starts with INTERFACE or cannot be read: it holds a variable, a
    substitution or a glob, or the word holds a substitution whose end is unclear."""
    text = _SUBSTITUTION.sub("$", _MAGIC.sub("", word))
    if "`" in text or "$(" in text or "${" in text:
        return True
    name = PurePath(text).name
    return name.startswith("INTERFACE") or "$" in name or not GLOB_CHARS.isdisjoint(name)
