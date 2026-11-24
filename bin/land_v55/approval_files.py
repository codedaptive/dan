from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def approval_files(team: Team) -> list[tuple[Path, dict]]:
    """Each approval record in approvals/ with its path, in name order: approvals/<commit_id>.json, and an old-form
    approvals/<change_id>.json written before approvals were keyed by commit. A file that cannot be read, is not JSON or
    is not a JSON object is left out; no folder is no records."""
    found = []
    for path in sorted((team.dir / "approvals").glob("*.json")):
        try:
            record = host.json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(record, dict):
            found.append((path, record))
    return found
