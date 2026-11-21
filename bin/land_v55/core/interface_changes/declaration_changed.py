# declaration_changed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def declaration_changed(seed, plus, read):
    """True when a line of the seed's declaration changed: from its first line to the line that opens its body
    (`{`, a trailing `:` or `=`), at most 8 lines. Body-only edits are not interface changes (A1)."""
    try:
        start = int(seed["span"].split("-")[0].lstrip("L"))
    except (KeyError, ValueError):
        return False
    lines = read(seed["path"])
    decl = []
    for n in range(start, min(start + 8, len(lines) + 1)):
        decl.append(n)
        text = lines[n - 1].rstrip()
        if "{" in text or text.endswith(":") or text.endswith("=") or text.endswith(";"):
            break
    return bool(set(decl) & plus.get(seed["path"], set()))
