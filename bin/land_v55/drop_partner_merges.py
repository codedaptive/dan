from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_partner_merges(tree: Path, bound: list, cfg: Path) -> None:
    """Abandon each empty commit of `(<bound>)..@-` with a partner commit (bound[1:]: partner_bound) among its
    parents: a commit of an empty partner merge (a merge the lead committed). It holds no change of its own (its tree
    is its parents' merge), so abandoning it leaves every tree as it was; jj rebases its descendants, @ among them,
    onto its parents."""
    revset = f"(({'|'.join(bound)})..@-) & children({'|'.join(bound[1:])}) & empty()"
    host.codeteam_jj._jj(["abandon", revset], tree, cfg, None)
