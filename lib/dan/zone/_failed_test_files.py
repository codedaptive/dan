"""The paths a whole FAIL's failure lines name, read from its whole log and its record's last lines."""
import os
from pathlib import Path

from dan.failures.words import failure_words
from dan.zone.record_path import record_path


def _failed_test_files(root: Path, key: str, d: str, rec: dict, *, ports) -> set[str] | None:
    """The paths (lane_rel_path's spelling) the failure lines of key's FAIL record rec name, plus its failing_files;
    None when neither its whole log nor its last lines hold a failure line. The whole log is read because the last
    lines (the last 40) lose pytest's FAILED lines once more than 40 lines follow them. A word that does not exist
    under root but does under DIR d is taken as d/word: pytest names files from its rootdir, which can be an ini
    folder below the root."""
    log = record_path(root, key).with_suffix(".log")
    lines = [*(ports.files.read_text(log, errors="replace").splitlines() if ports.files.exists(log) else []), *(rec.get("tail") or [])]
    failures = [words for words in (failure_words(line) for line in lines) if words is not None]
    if not failures:
        return None
    named = set()
    for w in (w for words in failures for w in words):
        p = ports.rules.lane_rel_path(w, root)
        if not ports.files.exists(root / p) and ports.files.exists(root / d / p):
            p = ports.rules.lane_rel_path(os.path.join(d, p), root)
        named.add(p)
    return named | {ports.rules.lane_rel_path(f, root) for f in rec.get("failing_files") or []}
