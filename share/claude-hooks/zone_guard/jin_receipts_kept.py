"""jin_receipts_kept: the guard's copy of land's G1 receipt rule (bin/land_v55/core/queue/jin_receipts_passing.py, SPEC
v5.5 §18 step 3, "Check receipts"), so a shell write G1 would land is kept. Land's code is read, not imported: it runs
in bin/codeteam-land's namespace. The two must give one answer; a change to land's rule is made here too."""
import glob
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

import zone_guard.config  # noqa: F401  (before codeteam_find_tool: it puts share/ on sys.path)
from codeteam_find_tool import find_tool


def jin_receipts_kept(tree: Path, files: list[str]) -> set[str]:
    """Of files (repo-relative), those G1 lets cross as ccjin receipts. Only a path validation/jin/<folder>/<name> is
    considered, for a folder holding an accepted receipt (_accepted): a <stem>.json in the tree passes when stem is
    that receipt; a tests-<h>.txt in the tree passes when that receipt's file names h as its tests list; a <stem>.json
    or tests-<stem>.txt removed passes when stem is 16 lowercase hex digits. Any other name and a deeper path never
    pass. ccjin is not called when no file has that form; ccjin not found, or an answer without a checks list, lets
    nothing pass."""
    shaped = {f: PurePosixPath(f).parts[2:] for f in files
              if len(PurePosixPath(f).parts) == 4 and PurePosixPath(f).parts[:2] == ("validation", "jin")}
    if not shaped:
        return set()
    accepted = _accepted(tree)
    return {f for f, (folder, name) in shaped.items()
            if folder in accepted and _passes(tree / "validation" / "jin" / folder, name, accepted[folder])}


def _passes(folder: Path, name: str, receipt: str) -> bool:
    """Whether folder/name passes, given the stem of the check's accepted receipt in folder."""
    if not (folder / name).exists():
        return re.fullmatch(r"[0-9a-f]{16}\.json|tests-[0-9a-f]{16}\.txt", name) is not None
    if name.endswith(".json"):
        return name.removesuffix(".json") == receipt
    if not (name.startswith("tests-") and name.endswith(".txt")):
        return False
    tests = json.loads((folder / f"{receipt}.json").read_text()).get("tests")
    return isinstance(tests, dict) and tests.get("list") == name.removeprefix("tests-").removesuffix(".txt")


def _accepted(tree: Path) -> dict[str, str]:
    """Each declared check's accepted receipt stem, keyed by the folder under validation/jin/ holding it, from one
    `ccjin status --json` in tree, parsed whatever the exit. A row's "receipt" is taken when it is a non-empty string,
    the row is not "in_store_only" and exactly one folder holds <receipt>.json (ccjin keeps a mixed-case check's
    receipts in a lowercased, hashed folder, not one named by the check's id)."""
    ccjin, _ = find_tool("ccjin")
    if ccjin is None:
        return {}
    try:
        status = json.loads(subprocess.run([ccjin, "status", "--json"], cwd=tree, stdin=subprocess.DEVNULL,
                                           capture_output=True, text=True).stdout)
    except ValueError:
        return {}
    if not (isinstance(status, dict) and isinstance(status.get("checks"), list)):
        return {}
    accepted = {}
    for row in status["checks"]:
        if not (isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("receipt"), str)
                and row["receipt"] and row.get("in_store_only") is not True):
            continue
        found = [p for p in (tree / "validation" / "jin").glob(f"*/{glob.escape(row['receipt'])}.json") if p.is_file()]
        if len(found) == 1:
            accepted[found[0].parent.name] = row["receipt"]
    return accepted
