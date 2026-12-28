"""The newest clean unit-group result at a commit for each key, in file order."""
import json
from pathlib import Path

from dan.zone.record_skipped_pass import record_skipped_pass


def _eligible(rec: dict, commit: str, key: str | None) -> bool:
    return rec.get("commit") == commit and rec.get("clean") is True and rec.get("group") == "unit" \
        and (key is None or rec.get("key") == key) \
        and not record_skipped_pass(rec)


def latest_commit_records(root: Path, commit: str, key: str | None, *, ports) -> list[tuple[int, dict]]:
    """File order, not timestamps, decides the newest eligible result for each key."""
    try:
        lines = ports.files.read_text(Path(ports.git.git_dir(str(root))) / "zone-test-commits.jsonl").splitlines()
    except OSError as error:
        if error.errno != 2:
            raise
        return []
    latest = {}
    for position, line in enumerate(lines):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict):
            continue
        if _eligible(rec, commit, key):
            latest[rec.get("key", "")] = (position, rec)
    return list(latest.values())
