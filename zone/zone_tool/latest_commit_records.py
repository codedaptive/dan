"""The newest clean unit-group result at a commit for each key, in file order."""
import json
from pathlib import Path

from zone_tool.git_dir import git_dir


def latest_commit_records(root: Path, commit: str, key: str | None) -> list[tuple[int, dict]]:
    """File order, not timestamps, decides the newest eligible result for each key."""
    try:
        lines = (git_dir(root) / "zone-test-commits.jsonl").read_text().splitlines()
    except FileNotFoundError:
        return []
    latest = {}
    for position, line in enumerate(lines):
        try:
            rec = json.loads(line)
        except ValueError:
            continue  # a line cut short by a crash mid-write says nothing about any run
        if not isinstance(rec, dict):
            continue
        if rec.get("commit") == commit and rec.get("clean") is True and rec.get("group") == "unit" \
                and (key is None or rec.get("key") == key):
            latest[rec.get("key", "")] = (position, rec)
    return list(latest.values())
