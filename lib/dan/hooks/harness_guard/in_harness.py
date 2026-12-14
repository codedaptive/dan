def in_harness(p, roots):
    return any(p == r or p.startswith(r + "/") for r in roots)
