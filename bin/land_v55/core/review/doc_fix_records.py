# doc_fix_records: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def doc_fix_records(team: Team, rec: dict, row_path: Path, row: dict) -> list[tuple[Path, dict]]:
    """The records besides the work order's own that hold its tip, as (path, record): its queue entry first, its
    review row second, then its set partners' review rows (a missing partner row is skipped). Read before the commit,
    so a missing queue entry stops doc-fix with nothing changed."""
    entry_file = entry_path(team, rec["wo"]) or die(f"{rec['wo']}: no queue entry holds it; run land again")
    partners = [team.dir / "reviews" / f"{safe(o['wo'])}.json" for o in row.get("with", [])]
    return [(entry_file, json.loads(entry_file.read_text())), (row_path, row),
            *((p, json.loads(p.read_text())) for p in partners if p.exists())]
