from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def own_work_tree(tree: Path) -> bool:
    """Whether git reads tree as its own work tree. A kept folder whose git link jj dropped is not one: there git
    reports a parent repository's status, or none, so its changes cannot be checked."""
    top = host.git(tree, "rev-parse", "--show-toplevel", check=False)
    return not top.returncode and host.Path(top.stdout.strip()).resolve() == tree.resolve()
