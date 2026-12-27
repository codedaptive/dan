import json
from pathlib import Path

from dan.landing.folders.affected_selection import AffectedSelection
from dan.landing.folders.affected_verdict import affected_verdict
from dan.ports.landing import LandingPorts

DEFAULT_TEST_GLOBS = ("test_*.py", "*_test.*", "*_tests.*", "*Tests.swift", "tests.rs")


def select_affected(ports: LandingPorts, folder: Path, sets: list[list[str]], globs: list[str]) -> AffectedSelection:
    if not any(sets):
        return AffectedSelection([[] for _ in sets], 0)
    _ting(ports, "checkpoint", "--fresh", str(folder))
    listing = json.loads(_ting(ports, "files", "-p", str(folder), "-j", "--format", "flat"))
    indexed = {row["path"] for row in listing["files"]}
    if not indexed:
        raise RuntimeError(f"ccting lists no indexed files in {folder}")
    suffixes = {Path(name).suffix for name in indexed}
    filters = dict.fromkeys([*DEFAULT_TEST_GLOBS, *globs])
    tests = []
    unresolved = 0
    for files in sets:
        missing = [name for name in files if name not in indexed and Path(name).suffix in suffixes
                   and ports.files.exists(folder / name)]
        found: dict[str, None] = {}
        for glob in filters if files else ():
            answer = json.loads(
                _ting(ports, "affected", "-p", str(folder), "-j", "-d", "1000", "--filter", glob, *files))
            reasons = answer["completeness"]["reasons"]
            if refusal := affected_verdict(reasons, missing):
                raise RuntimeError(f"ccting affected for {', '.join(files)}: {refusal}")
            unresolved = max([unresolved, *(int(reason["detail"].partition(" ")[0]) for reason in reasons
                                            if reason["kind"] == "unresolved")])
            found.update(dict.fromkeys(answer["affectedTests"]))
        tests.append(list(found))
    return AffectedSelection(tests, unresolved)


def _ting(ports: LandingPorts, *args: str) -> str:
    run = ports.run_tool([ports.ting, *args])
    if run.returncode:
        raise RuntimeError(f"ccting {args[0]} exited {run.returncode}: {run.stderr.strip()}")
    return run.stdout
