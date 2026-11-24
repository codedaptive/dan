"""The paths a whole FAIL's failure lines name, read from its whole log and its record's last lines."""
import os
from pathlib import Path

from lane_rel_path import lane_rel_path
from lane_strip_colour import lane_strip_colour
from zone_tool.record_path import record_path


def _line_words(line: str) -> list[str] | None:
    """The words one colour-stripped line names as failing, or None when it is not a failure line. test-one's
    `FAIL <files> (exit N, ..)` names each word before "(exit", a folder leg's label too; pytest's
    `FAILED <file>::<test>` and `ERROR <file>` name their first word's part before "::"."""
    if line.startswith("FAIL "):
        return line[len("FAIL "):].split("(exit")[0].split()
    if line.startswith(("FAILED ", "ERROR ")):
        return [w.split("::")[0] for w in line.split()[1:2]]
    return None


def _failed_test_files(root: Path, key: str, d: str, rec: dict) -> set[str] | None:
    """The paths (lane_rel_path's spelling) the failure lines of key's FAIL record rec name, plus its failing_files;
    None when neither its whole log nor its last lines hold a failure line. The whole log is read because the last
    lines (the last 40) lose pytest's FAILED lines once more than 40 lines follow them. A word that does not exist
    under root but does under DIR d is taken as d/word: pytest names files from its rootdir, which can be an ini
    folder below the root."""
    log = record_path(root, key).with_suffix(".log")
    lines = [*(log.read_text(errors="replace").splitlines() if log.exists() else []), *(rec.get("tail") or [])]
    failures = [words for words in (_line_words(lane_strip_colour(l)) for l in lines) if words is not None]
    if not failures:
        return None
    named = set()
    for w in (w for words in failures for w in words):
        p = lane_rel_path(w, root)
        if not (root / p).exists() and (root / d / p).exists():
            p = lane_rel_path(os.path.join(d, p), root)
        named.add(p)
    return named | {lane_rel_path(f, root) for f in rec.get("failing_files") or []}
