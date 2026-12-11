"""insert_mode: the input box shows vim's `-- INSERT --` (SPEC-api-retry-wait §2.2)."""
from .plain import plain


def insert_mode(text, last=15):
    """True when one of the bottom `last` lines of a screen shows `-- INSERT --`."""
    return any("-- INSERT --" in plain(x) for x in text.splitlines()[-last:])
