# jin_receipts_passing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def jin_receipts_passing(tree: str, files: list[str]) -> set[str]:
    """Of files, those G1's walls let cross as ccjin receipts (SPEC v5.5 §18 step 3, "Check receipts"). Only a path
    validation/jin/<folder>/<name> is considered, for a folder holding an accepted receipt (_accepted): a <stem>.json
    in the tree passes when stem is that receipt; a tests-<h>.txt in the tree passes when that receipt's file names h as
    its tests list or its earlier list (the list a rerun whose test names changed replaced); a <stem>.json or
    tests-<stem>.txt the request removes passes when stem is 16 lowercase hex digits and the commit at the tree's HEAD
    holds any receipt of the same check in that folder, even under a different name. Any other name,
    a deeper path and everything under .jin/ never pass. ccjin is not called when no file has the form
    validation/jin/<folder>/<name>; ccjin not found, or an answer without a checks list, lets nothing pass."""
    shaped = {f: Path(f).parts[2:] for f in files
              if len(Path(f).parts) == 4 and Path(f).parts[:2] == ("validation", "jin")}
    if not shaped:
        return set()
    accepted = _accepted(tree)
    return {f for f, (folder, name) in shaped.items()
            if folder in accepted and _passes(tree, folder, name, accepted[folder])}


def _passes(tree: str, folder: str, name: str, receipt: str) -> bool:
    """Whether validation/jin/folder/name in tree passes, given the stem of the check's accepted receipt in folder. A
    tests-<h>.txt in the tree passes when that receipt's tests field names h as its "list" or its "earlier_list". A
    name not in the tree is a removal: it passes when it has a receipt's or tests list's shape and the commit at HEAD
    holds any receipt of that check in the same folder (SPEC v5.5 §18 step 3)."""
    path = Path(tree) / "validation" / "jin" / folder
    if not (path / name).exists():
        return (re.fullmatch(r"[0-9a-f]{16}\.json|tests-[0-9a-f]{16}\.txt", name) is not None
                and _head_holds_receipt(tree, folder))
    if name.endswith(".json"):
        return name.removesuffix(".json") == receipt
    if not (name.startswith("tests-") and name.endswith(".txt")):
        return False
    tests = json.loads((path / f"{receipt}.json").read_text()).get("tests")
    return (isinstance(tests, dict)
            and name.removeprefix("tests-").removesuffix(".txt") in (tests.get("list"), tests.get("earlier_list")))


def _head_holds_receipt(tree: str, folder: str) -> bool:
    prefix = f"validation/jin/{folder}/"
    listing = git(tree, "ls-tree", "HEAD", prefix, check=False).stdout
    return any(meta.split()[1:2] == ["blob"] and path.startswith(prefix)
               and re.fullmatch(r"[0-9a-f]{16}\.json", path.removeprefix(prefix)) is not None
               for meta, _, path in (line.partition("\t") for line in listing.splitlines()))


def _accepted(tree: str) -> dict[str, str]:
    """Each declared check's accepted receipt stem, keyed by the folder under validation/jin/ holding it, from one
    `ccjin status --json` in tree, parsed whatever the exit (2 with an empty checks list when a .json file in a check's
    validation/jin/ folder is not a receipt). A row's "receipt" names the newest receipt in the tree whose signature
    holds and whose name is its id, whether or not the code it covers changed since; it is taken when it is a
    non-empty string, the row is not "in_store_only" and exactly one folder holds <receipt>.json. The folder is found by
    that name because ccjin keeps a mixed-case check's receipts in a lowercased, hashed folder, not one named by the
    check's id, and status gives "receipt_file" null even for a proven check. A check ccjin gives
    no receipt for has none accepted, so its files fail G1 even where ccjin made them. Empty when ccjin is not found
    or answers no checks list."""
    ccjin, _ = find_tool("ccjin")
    if ccjin is None:
        return {}
    try:
        status = json.loads(
            subprocess.run([ccjin, "status", "--json"], cwd=tree, capture_output=True, text=True).stdout)
    except ValueError:
        return {}
    if not (isinstance(status, dict) and isinstance(status.get("checks"), list)):
        return {}
    accepted = {}
    for row in status["checks"]:
        if not (isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("receipt"), str)
                and row["receipt"] and row.get("in_store_only") is not True):
            continue
        found = [p for p in Path(tree, "validation", "jin").glob(f"*/{glob.escape(row['receipt'])}.json")
                 if p.is_file()]
        if len(found) == 1:
            accepted[found[0].parent.name] = row["receipt"]
    return accepted
