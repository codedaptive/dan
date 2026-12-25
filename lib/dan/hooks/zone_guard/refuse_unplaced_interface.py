from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.docs_seat import docs_seat


def refuse_unplaced_interface(ctx, word: str, *, may_name: bool = False) -> None:
    """Refuse the docs seat a write word the guard cannot place when its last part holds INTERFACE, or when the
    caller already found that it may name an INTERFACE file."""
    if docs_seat(ctx) and (may_name or "INTERFACE" in word.rsplit("/", 1)[-1]):
        deny(f"{PKG_ROUTE}cannot resolve {word!r} to rule out INTERFACE files; send the change to the designer")
