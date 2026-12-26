import json
from pathlib import Path

from dan.landing.folders.affected_verdict import affected_verdict
from dan.ports.landing import LandingPorts

DEFAULT_TEST_GLOBS = ("test_*.py", "*_test.*", "*_tests.*", "*Tests.swift", "tests.rs")


def affected_tests(ports: LandingPorts, folder: Path, sets: list[list[str]], globs: list[str]) -> list[list[str]]:
    """The test files, by DEFAULT_TEST_GLOBS and globs, Ting says each set of files reaches in folder.
    Raises RuntimeError when Ting fails or an answer cannot decide (affected_verdict)."""
    if not any(sets):
        return [[] for _ in sets]
    _ting(ports, "checkpoint", "--fresh", str(folder))
    listing = json.loads(_ting(ports, "files", "-p", str(folder), "-j", "--format", "flat"))
    indexed = {row["path"] for row in listing["files"]}
    if not indexed:
        raise RuntimeError(f"ccting lists no indexed files in {folder}")
    suffixes = {Path(name).suffix for name in indexed}
    filters = dict.fromkeys([*DEFAULT_TEST_GLOBS, *globs])
    tests = []
    for files in sets:
        missing = [name for name in files if name not in indexed and Path(name).suffix in suffixes
                   and ports.files.exists(folder / name)]
        found: dict[str, None] = {}
        for glob in filters if files else ():
            answer = json.loads(
                _ting(ports, "affected", "-p", str(folder), "-j", "-d", "1000", "--filter", glob, *files))
            if refusal := affected_verdict(answer["completeness"]["reasons"], missing):
                raise RuntimeError(f"ccting affected for {', '.join(files)}: {refusal}")
            found.update(dict.fromkeys(answer["affectedTests"]))
        tests.append(list(found))
    return tests


def _ting(ports: LandingPorts, *args: str) -> str:
    run = ports.run_tool([ports.ting, *args])
    if run.returncode:
        raise RuntimeError(f"ccting {args[0]} exited {run.returncode}: {run.stderr.strip()}")
    return run.stdout
