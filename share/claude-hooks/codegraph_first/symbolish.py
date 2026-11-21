import re

from codegraph_first.defn import DEFN


def symbolish(p):
    """True when the pattern names code symbols: one symbol, an alternation whose every branch is a symbol
    (`A|B|c_d`), or a definition search (`fn name`, `struct Name`, `func name`)."""
    p = p.strip()
    m = DEFN.match(p)
    if m:
        return True
    alts = [x for x in re.split(r"\\?\|", p) if x != ""]
    if len(alts) > 1:
        return all(_one_symbol(x) for x in alts)
    return _one_symbol(p)


def _one_symbol(p):
    """A pattern that names a code symbol: CamelCase, snake_case, Type.member or a::path, or a whole-word
    identifier. Plain lowercase words, phrases and regex soup are prose or text, and pass."""
    core = re.sub(r"^(\\b|\\<|\^)|(\\b|\\>|\$)$", "", p.strip()).replace("\\b", "")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*((\.|::)[A-Za-z_][A-Za-z0-9_]*)*(\\?\()?", core):
        return False
    core = core.rstrip("(\\")
    if "::" in core or "." in core or "_" in core.strip("_"):
        return True
    return bool(re.search(r"[a-z][A-Z]|^[A-Z][a-z]+[A-Z]|^[A-Z][a-z0-9]{2,}$", core))
