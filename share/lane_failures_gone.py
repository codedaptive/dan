"""lane_failures_gone: whether every test file a failing run named has since been deleted.

test-one writes "FAIL <files> (exit N)"; pytest writes "FAILED <file>::<test>" and "ERROR <file>::<test>". Only
words ending .py or .sh count as test files. A deleted failure cannot be rerun on its own, so zone-tool's whole-run
guard counts it as unlocked.
"""
from pathlib import Path

from lane_rel_path import rel_path


def _named(line: str) -> list[str]:
    """The words of one line that name failing test files, before the extension filter."""
    if line.startswith("FAIL "):
        return line[len("FAIL "):].split("(exit")[0].split()
    if line.startswith(("FAILED ", "ERROR ")):
        return [w.split("::")[0] for w in line.split()[1:2]]
    return []


def failures_gone(lines: list[str], root: Path) -> bool:
    """True when the lines name at least one failing test file and none of them exists under root."""
    files = [rel_path(w, root) for line in lines for w in _named(line) if w.endswith((".py", ".sh"))]
    return bool(files) and not any((root / f).exists() for f in files)
