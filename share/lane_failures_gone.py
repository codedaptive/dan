"""lane_failures_gone: whether every test file a failing run named has since been deleted.

The files named are every name in a record's failing_files plus those its last lines give, each line's colour
stripped first. A FAIL line (test-one's "FAIL <files> (exit N)") names its words before "(exit"; a FAILED or ERROR
line (pytest's "FAILED <file>::<test>") names only its first word, the part before "::". Of those words, one with a
suffix of any kind is a file; one without ("FAIL 2 pytest files (exit 1)") is not, and other lines name none. A deleted failure cannot be rerun on its own, so zone-tool's whole-run guard counts
it as unlocked.
"""
from pathlib import Path

from lane_rel_path import lane_rel_path
from lane_strip_colour import lane_strip_colour


def _named(line: str) -> list[str]:
    """The words of one colour-stripped line that name failing test files, before the suffix filter."""
    if line.startswith("FAIL "):
        return line[len("FAIL "):].split("(exit")[0].split()
    if line.startswith(("FAILED ", "ERROR ")):
        return [w.split("::")[0] for w in line.split()[1:2]]
    return []


def lane_failures_gone(lines: list[str], failing_files: list[str], root: Path) -> bool:
    """True when failing_files and lines name at least one test file and none of them exists under root."""
    named = (w for line in lines for w in _named(lane_strip_colour(line)) if Path(w).suffix)
    files = [lane_rel_path(w, root) for w in (*failing_files, *named)]
    return bool(files) and not any((root / f).exists() for f in files)
