# stamp_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_entry(ledger: str | None, row: dict) -> str:
    path = Path(os.path.expanduser(ledger), "changelog", f"{row['wo']}.md") if ledger else None
    text = path.read_text().strip() if path and path.exists() else row["entry"]
    return text if text.startswith("- ") else f"- {row['wo']}: {text}"
