# units_pass: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def units_pass(codes: Iterable[int]) -> bool:
    """Every scheduled unit step needs a passing commit record; no steps need no evidence."""
    return all(code == 0 for code in codes)
