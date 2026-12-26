from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.readable_name import readable_name


def _placed_unreadable(word: str) -> bool:
    folder, slash, _ = word.rpartition("/")
    return bool(slash) and "$" not in folder and "`" not in folder and readable_name(word) is None


def refuse_unplaced_interface(ctx, word: str, *, may_name: bool = False) -> None:
    """Refuse the docs seat a write word whose literal folder is followed by a last part that cannot be read
    (readable_name), whose last part holds INTERFACE in any case, or that the caller already found may name an
    INTERFACE file."""
    last = word.rsplit("/", 1)[-1]
    if docs_seat(ctx) and (may_name or _placed_unreadable(word) or "interface" in last.casefold()):
        deny(f"{PKG_ROUTE}cannot resolve {word!r} to a name that is not an INTERFACE file; use a literal name or "
             "send the change to the designer")
