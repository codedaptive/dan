"""detached_wo_branches: the branches of open work orders whose trees the landing tool has on a detached HEAD.

codeteam-land's check of a landing set (merge_set_tips) detaches the first member's tree onto the members' merged
tips for the whole of Stage 2, then checks its branch out again. On tessera that takes an hour or more. Meanwhile git
lists the tree with no branch, so the branch audit counted the open work order's branch as checked out nowhere and
flagged it on every patrol (Orc-Tessera #4346, D482). The landing tool's own record of an open work order names its
tree and branch, so a detached tree is matched to its branch by that record, never by its folder's name.
"""
import json
from pathlib import Path

from dan.ports.files import Files


def detached_wo_branches(files: Files, wo_dir: Path, porcelain: list[str]) -> set[str]:
    """Branches named by open work order records in wo_dir (<wo>.json with no <wo>.landed.json or <wo>.retired.json)
    whose recorded tree `git worktree list --porcelain` (its lines, porcelain) shows on a detached HEAD. A record that
    cannot be read is skipped."""
    detached, tree = set(), None
    for line in porcelain:
        if line.startswith("worktree "):
            tree = line[len("worktree "):]
        elif line == "detached" and tree:
            detached.add(files.realpath(tree))
    if not detached:
        return set()
    branches = set()
    for path in files.glob(Path(wo_dir), '*.json'):
        wo = path.name[:-len(".json")]
        if "." in wo or files.exists(path.parent / f'{wo}.landed.json') or files.exists(path.parent / f'{wo}.retired.json'):
            continue
        try:
            rec = json.loads(files.read_text(path))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("branch") and rec.get("tree") \
                and files.realpath(str(rec["tree"])) in detached:
            branches.add(str(rec["branch"]))
    return branches
