"""Which changed validation files belong to an accepted receipt."""
import glob
import json
import re
from pathlib import Path, PurePosixPath

from dan.model.records import Receipt


def passing(tree: str | Path, files: list[str], *, status, exists, read_text, matches, head_blobs) -> set[str]:
    """Of files (repo-relative), those G1's walls let cross as ccjin receipts. Only a path
    validation/jin/<folder>/<name> is considered, for a folder holding an accepted receipt (_accepted): a <stem>.json
    in the tree passes when stem is that receipt; a tests-<h>.txt in the tree passes when that receipt's file names h as
    its tests list or its earlier tests list; a <stem>.json or tests-<stem>.txt the request removes passes when stem
    is 16 lowercase hex digits and the commit at the tree's HEAD holds any receipt of that check in folder. Any other
    name, a deeper path and everything under .jin/ never pass. ccjin is not called when no file has the form
    validation/jin/<folder>/<name>; ccjin not found, or an answer without a checks list, lets nothing pass."""
    shaped = {f: PurePosixPath(f).parts[2:] for f in files
              if len(PurePosixPath(f).parts) == 4 and PurePosixPath(f).parts[:2] == ("validation", "jin")}
    if not shaped:
        return set()
    jin = Path(tree) / "validation" / "jin"
    accepted = _accepted(status(tree), jin, matches)
    return {f for f, (folder, name) in shaped.items()
            if folder in accepted and _passes(tree, folder, name, accepted[folder], exists, read_text, head_blobs)}


def _passes(tree: str | Path, folder: str, name: str, receipt: str, exists, read_text, head_blobs) -> bool:
    path = Path(tree) / "validation" / "jin" / folder
    if not exists(path / name):
        if not re.fullmatch(r"[0-9a-f]{16}\.json|tests-[0-9a-f]{16}\.txt", name):
            return False
        prefix = f"validation/jin/{folder}/"
        return any(blob.startswith(prefix) and re.fullmatch(r"[0-9a-f]{16}\.json", blob.removeprefix(prefix))
                   for blob in head_blobs(tree, prefix))
    if name.endswith(".json"):
        return name.removesuffix(".json") == receipt
    if not (name.startswith("tests-") and name.endswith(".txt")):
        return False
    record: Receipt = json.loads(read_text(path / f"{receipt}.json"))
    tests = record.get("tests")
    return (isinstance(tests, dict)
            and name.removeprefix("tests-").removesuffix(".txt") in (tests.get("list"), tests.get("earlier_list")))


def _accepted(status, jin, matches):
    if not (isinstance(status, dict) and isinstance(status.get("checks"), list)):
        return {}
    accepted = {}
    for row in status["checks"]:
        if not (isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("receipt"), str)
                and row["receipt"] and row.get("in_store_only") is not True):
            continue
        found = matches(jin, f"*/{glob.escape(row['receipt'])}.json")
        if len(found) == 1:
            accepted[found[0].parent.name] = row["receipt"]
    return accepted
