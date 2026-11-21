def rung(L, role, fam, level):
    r = L.get(role, {}).get(fam) or {}
    alias = L.get("_aliases", {}).get(fam)
    if not r and alias:
        r = L.get(role, {}).get(alias) or {}
    return r.get((level or "").lower())
