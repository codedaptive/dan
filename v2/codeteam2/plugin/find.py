def find(d, key):
    """The first value for key anywhere in nested dicts and lists."""
    if isinstance(d, dict):
        if key in d and d[key] not in (None, ""):
            return d[key]
        for v in d.values():
            r = find(v, key)
            if r is not None:
                return r
    elif isinstance(d, list):
        for v in d:
            r = find(v, key)
            if r is not None:
                return r
    return None
