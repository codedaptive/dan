# install_union_logs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def install_union_logs(common, decided=frozenset()):
    """Changelogs merge by union in every worktree (info/ is shared), so two work orders that each add an entry never
    clash (Bob, 2026-11-08: a shared append-only log bounced six landings in a morning). The block is rewritten when it
    differs, so a change to UNION_LOGS reaches teams that have the old list, and a line codeteam once wrote and no
    longer does (DECISIONS.md, RULINGS.md) is dropped. A family in `decided` (the product's own .gitattributes sets its
    merge, product_union_families) is left out of the block. Returns True when it wrote the file, False when its text
    was already right."""
    f = common / "info" / "attributes"
    f.parent.mkdir(parents=True, exist_ok=True)
    ours = {f"{p} merge=union" for p in (*UNION_LOGS, "DECISIONS.md", "RULINGS.md")}  # every pattern codeteam ever wrote
    old = f.read_text() if f.exists() else None
    keep, inside = [], False
    for line in (old or "").splitlines():
        if line.startswith(UNION_MARK):
            inside = True
            continue
        if line.startswith(UNION_END):
            inside = False
            continue
        if inside and line in ours:
            continue                    # codeteam's own line: rewritten below; anything else in the file stays (#1891)
        inside = inside and line in ours
        keep.append(line)
    new = ("".join(x + "\n" for x in keep) + UNION_MARK + ", so two work orders adding entries never clash\n"
           + "".join(f"{p} merge=union\n" for p in UNION_LOGS if union_family(p) not in decided)
           + UNION_END + "\n")
    if new == old:
        return False
    f.write_text(new)
    return True
