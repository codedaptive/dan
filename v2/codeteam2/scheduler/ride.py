"""Whether a waiting item rides along with real mail."""


def _ride(item):
    return bool(item[3]) if len(item) > 3 else False
