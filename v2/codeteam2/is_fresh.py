"""Whether a waiting item is a fresh message (store.py)."""


def is_fresh(item: tuple) -> bool:
    """A waiting item (mid, ts_epoch[, kind[, ride[, fresh]]]) is fresh when its fifth element is true; a shorter
    item is not."""
    return bool(item[4]) if len(item) > 4 else False
