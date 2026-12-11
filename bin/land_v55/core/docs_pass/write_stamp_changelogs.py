# write_stamp_changelogs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def write_stamp_changelogs(team: Team, tree: Path, logs: dict) -> None:
    today = dt.date.today().isoformat()
    ledger = guard_ledger(team)
    for file, log in logs.items():
        path = tree / file
        text = path.read_text() if path.exists() else f"# {path.name[:-len('_CHANGELOG.md')]} changelog\n\n" \
            "Append-only: newest at the end. Written at each promotion; never edited by hand.\n"
        for doc, section in log["moved"]:
            text = text.rstrip("\n") + f"\n\n## Earlier entries, moved from {Path(doc).name} on {today}\n\n{section}\n"
        text = text.rstrip("\n") + f"\n\n## {'.'.join(map(str, log['version']))} -- {today}\n\n" \
            + "\n".join(stamp_entry(ledger, row) for row in sorted(log["wos"], key=lambda row: row["time"])) + "\n"
        path.write_text(text)
