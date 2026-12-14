"""order_trees: the work order trees under a team's worktree root, for the watchdog's disk sweeps.

Two sources, because neither alone sees every tree: the landing tool's open work order records (land/wo/*.json, each
naming its tree, which may live outside root/wo), and every root/wo/<lane>/<name> folder holding a .git entry, which
catches trees with no record (cancelled WorktreeCreate starts; Orc-Codeteam #2360: 19-27 GB each in tessera). The
landing tool's own clones (land/itest, land/validate) are listed only when a record names them.
"""
import json
from pathlib import Path


def order_trees(root: Path, *, files=None) -> set[Path]:
    """The trees named by root/land/wo's records that are not landed or retired (a record that cannot be read, is not
    a JSON object, or whose tree is not a string is skipped), plus every root/wo/*/* folder with a .git file or
    folder."""
    trees = set()
    glob = files.glob if files else Path.glob
    for f in glob(root / "land" / "wo", "*.json"):
        if f.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = json.loads(files.read_text(f) if files else f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and isinstance(rec.get("tree"), str):
            trees.add(Path(rec["tree"]))
    for p in glob(root / "wo", "*/*"):
        directory = (files.exists(p) and files.info(p).is_dir) if files else p.is_dir()
        if directory and (files.exists(p / ".git") if files else (p / ".git").exists()):
            trees.add(p)
    return trees
