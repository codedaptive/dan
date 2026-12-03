from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def request_roots(tree: Path, bound: list, cfg: Path) -> list[str]:
    """The commit IDs of the roots of `(<bound>)..@-` in the folder (bound: merge_parents' first entry, then
    partner_bound). A landing set member's request has one, its first commit (SPEC v5.5 §17 step 3); none when nothing
    is committed. The caller judges none or more than one."""
    jj = host.codeteam_jj
    return jj._log(tree, f"roots(({'|'.join(bound)})..@-)", jj._LIST_COMMITS, cfg, None).split()
