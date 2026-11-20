from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def raise_security_findings(team: Team, rec: dict) -> None:
    """Raise each security finding in a request folder's guard file before the folder is removed (rule 12, SPEC
    tatertot stage 4 §4.2): one NOTE each to the orchestrator. A joined folder's findings (rec has "joined") are also
    held in SECURITY_HELD_DIR/<zone>.jsonl, filed when the zone's next squash publishes (file_held_findings); an
    unjoined folder's code never lands, so nothing is held. A tree with no .git, an unresolved git dir, a missing guard
    file and a malformed one raise nothing and never raise."""
    tree = host.Path(rec["tree"])
    if not (tree / ".git").exists():
        return
    r = host.git(tree, "rev-parse", "--path-format=absolute", "--git-dir", check=False)
    gitdir = r.stdout.strip()
    if r.returncode or not gitdir:
        return
    found = _security_findings(host.Path(gitdir) / host.GUARD_FILE)
    if not found:
        return
    zone, wo, joined = rec["zone"], rec["wo"], "joined" in rec
    if joined:
        _hold(team, zone, [{"wo": wo, "zone": zone, "where": f.get("where"), "severity": f.get("severity"),
                            "owner": f.get("owner", zone), "text": f.get("text"), "reason": f.get("reason"),
                            "time": host.now()} for f in found])
    state = (f"held for zone {zone}'s next publish" if joined
             else "not held: the folder was not joined, so its code never lands")
    for f in found:
        team.notify(team.c("orchestrator", "orc"), "NOTE",
                    f"SECURITY | zone {zone} | wo {wo} | sev {f.get('severity')} | {f.get('where')}: {f.get('text')} "
                    f"| owner {f.get('owner', zone)}. Raised as its request folder is removed; {state}.")


def _security_findings(guard: Path) -> list[dict]:
    """The findings of kind security in every reviews entry of the guard file, in order. [] for a missing or unreadable
    file, text that is not JSON, or a root or `reviews` not of the shape {"reviews": [...]}; a review or finding not
    of the shape {"findings": [{...}]} is skipped."""
    try:
        data = host.json.loads(guard.read_text())
    except (OSError, ValueError):
        return []
    reviews = data.get("reviews") if isinstance(data, dict) else None
    if not isinstance(reviews, list):
        return []
    found = []
    for review in reviews:
        items = review.get("findings") if isinstance(review, dict) else None
        if isinstance(items, list):
            found += [f for f in items if isinstance(f, dict) and f.get("kind") == "security"]
    return found


def _hold(team: Team, zone: str, rows: list[dict]) -> None:
    """Append rows to the zone's held file under FindingsLock, skipping a row already held with the same wo, where,
    severity and text, so a removal tried twice holds each finding once; written whole through a temporary file."""
    path = team.dir / host.SECURITY_HELD_DIR / f"{zone}.jsonl"
    path.parent.mkdir(exist_ok=True)
    with host.FindingsLock(team):
        lines = path.read_text().splitlines() if path.exists() else []
        held = {_key(row) for row in map(_parsed, lines) if row}
        for row in rows:
            if _key(row) not in held:
                held.add(_key(row))
                lines.append(host.json.dumps(row))
        tmp = path.with_name(f".{path.name}.tmp")
        tmp.write_text("".join(line + "\n" for line in lines))
        host.os.replace(tmp, path)


def _parsed(line: str) -> dict | None:
    """A held line as a dict, or None for one that is not a JSON object (kept as it is, never matched)."""
    try:
        row = host.json.loads(line)
    except ValueError:
        return None
    return row if isinstance(row, dict) else None


def _key(row: dict) -> tuple:
    return (row.get("wo"), row.get("where"), host.json.dumps(row.get("severity")), row.get("text"))
