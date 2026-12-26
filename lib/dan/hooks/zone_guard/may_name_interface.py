from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.names_protected_doc import names_protected_doc
from dan.hooks.zone_guard.readable_name import readable_name


def may_name_interface(word: str) -> bool:
    """Whether the last part of a write word names an INTERFACE file in any case, holds a glob or cannot be read
    (readable_name)."""
    name = readable_name(word)
    return name is None or names_protected_doc(name, ("INTERFACE",)) or not GLOB_CHARS.isdisjoint(name)
