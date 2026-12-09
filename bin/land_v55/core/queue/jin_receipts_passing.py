# jin_receipts_passing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def jin_receipts_passing(tree: str, files: list[str]) -> set[str]:
    """Of files, those G1's walls let cross as ccjin receipts (SPEC v5.5 §18 step 3, "Check receipts"). Only a path
    validation/jin/<check>/<name> is considered, for a <check> the tree's jin.toml files declare (`ccjin checks`):
    a receipt file <stem>.json in the tree passes when ccjin accepts it (_accepted); a tests list tests-<h>.txt
    passes when an accepted receipt in the same folder names h as its tests list; a <stem>.json the request removes
    passes when the tree's folder holds at least one accepted receipt for the check. A removed tests list, any other
    name, a deeper path and everything under .jin/ never pass. ccjin is not called when no file has the
    form validation/jin/<check>/<name>; ccjin not found, or an answer that is not JSON, lets nothing pass."""
    shaped = {f: Path(f).parts[2:] for f in files
              if len(Path(f).parts) == 4 and Path(f).parts[:2] == ("validation", "jin")}
    if not shaped:
        return set()
    ccjin, _ = find_tool("ccjin")
    if ccjin is None:
        return set()
    checks = _ccjin_json(ccjin, tree, "checks")
    if not isinstance(checks, dict):
        return set()
    declared = {c.get("id") for c in checks.get("checks", []) if isinstance(c, dict)}
    accepted = {check: _accepted(ccjin, tree, check) for check, _ in shaped.values() if check in declared}
    return {f for f, (check, name) in shaped.items()
            if check in accepted and _passes(Path(tree), check, name, accepted[check])}


def _passes(tree: Path, check: str, name: str, accepted: dict[str, dict]) -> bool:
    """Whether validation/jin/<check>/<name> passes, given the folder's accepted receipts by stem."""
    if name.endswith(".json"):
        stem = name.removesuffix(".json")
        return stem in accepted if (tree / "validation" / "jin" / check / name).exists() else bool(accepted)
    if name.startswith("tests-") and name.endswith(".txt") and (tree / "validation" / "jin" / check / name).exists():
        h = name.removeprefix("tests-").removesuffix(".txt")
        return any(isinstance(r.get("tests"), dict) and r["tests"].get("list") == h for r in accepted.values())
    return False


def _accepted(ccjin: str, tree: str, check: str) -> dict[str, dict]:
    """The receipts in the tree's validation/jin/<check>/ that ccjin accepts as its own, by stem, each with its file's
    JSON: `ccjin show <stem> --json` answers an object whose "receipt" is the stem, whose "shared" is true (answered
    from the tree's file, not from a local .jin/ store) and whose check id is <check>. Exit 0 (proven) and 1 (a
    genuine failed receipt) both answer for the receipt, so the exit is not read."""
    found = {}
    for p in sorted((Path(tree) / "validation" / "jin" / check).glob("*.json")):
        shown = _ccjin_json(ccjin, tree, "show", p.stem)
        if not (isinstance(shown, dict) and shown.get("receipt") == p.stem and shown.get("shared") is True
                and isinstance(shown.get("check"), dict) and shown["check"].get("id") == check):
            continue
        try:
            body = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(body, dict):
            found[p.stem] = body
    return found


def _ccjin_json(ccjin: str, tree: str, *args: str):
    """ccjin's --json answer to args, run in tree, parsed whatever the exit; None when it is not JSON."""
    r = subprocess.run([ccjin, *args, "--json"], cwd=tree, capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None
