from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def stamp_name(team: Team, h: str, new: bool = False) -> str | None:
    """The docs stamp's work order name for the promotion h, or None when it has none and new is False.

    A promotion is named by date and sequence (docs-stamp-<date>-<n>), so no commit id reaches a public export through
    the stamp's name or commit message. The map in docs-stamp-names.json keeps each promotion's name, so a retry of the
    same promotion, on any later day, finds the stamp it cut. A promotion stamped under a docs-stamp-<h[:10]> name has a
    record of that name and keeps it. Called under stage7's Lock, so two promotions never take the same number."""
    path = team.dir / "docs-stamp-names.json"
    names = host.json.loads(path.read_text()) if path.exists() else {}
    wo_dir = team.dir / "wo"
    hashed = f"docs-stamp-{h[:10]}"
    if h in names:
        return names[h]
    if (wo_dir / f"{hashed}.json").exists() or (wo_dir / f"{hashed}.landed.json").exists():
        return hashed
    if not new:
        return None
    taken = set(names.values())
    date = host.dt.date.today().isoformat()
    n = 1
    while f"docs-stamp-{date}-{n}" in taken or any(
            (wo_dir / f"docs-stamp-{date}-{n}{end}").exists() for end in (".json", ".landed.json", ".retired.json")):
        n += 1
    names[h] = f"docs-stamp-{date}-{n}"
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(host.json.dumps(names, indent=2) + "\n")
    host.os.replace(tmp, path)
    return names[h]
