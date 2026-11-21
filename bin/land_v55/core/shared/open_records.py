# open_records: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def open_records(team) -> list[tuple[Path, dict]]:
    """Each open work order's record file and record (not .landed or .retired). A record a concurrent retire or land
    removed between the listing and the read, or one that does not parse, is skipped (codeteam-jj S-12, D442;
    mortar #4234's crash was one)."""
    found = []
    for path in sorted((team.dir / "wo").glob("*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            found.append((path, json.loads(path.read_text())))
        except (FileNotFoundError, ValueError):
            continue
    return found
