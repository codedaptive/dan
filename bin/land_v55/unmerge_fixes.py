from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def unmerge_fixes(tree: Path, bound: list, first: str, cfg: Path) -> tuple[bool, list]:
    """Rebase each request commit that has a partner commit (bound[1:]: partner_bound) among its parents onto its
    other parents, oldest first, so the request is one line. The first commit stays on its merge when it changes a
    path outside validation/jin/ (shared's join then rebases the request from it); a receipts-only first is rebased
    like the rest. Returns whether any fix was rebased (a rebased commit, the root or its descendants up to @-,
    changing a path outside validation/jin/) and the partner parents each rebased root had (one set per root)."""
    jj, partners = host.codeteam_jj, "|".join(bound[1:])
    revset = f"roots((({'|'.join(bound)})..@-) & children({partners}) ~ ({first} & files(~{host.RECEIPTS})))"
    fixed, sides = False, []
    # Rebasing one root rewrites its descendants, so the next one is looked up again rather than taken from a list.
    while root := jj._log(tree, revset, jj._LIST_COMMITS, cfg, None).split():
        fixed = fixed or bool(jj._log(tree, f"({root[0]}::@-) & files(~{host.RECEIPTS})", jj._LIST_COMMITS, cfg,
                                      None).split())
        sides.append(set(jj._log(tree, f"parents({root[0]}) & ({partners})", jj._LIST_COMMITS, cfg, None).split()))
        onto = jj._log(tree, f"parents({root[0]}) ~ ({partners})", jj._LIST_COMMITS, cfg, None).split()
        jj._jj(["rebase", "-s", root[0], *(arg for parent in onto for arg in ("-o", parent))], tree, cfg, None)
    return fixed, sides
