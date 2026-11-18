#!/usr/bin/env python3
"""The full drive's safety net: every integration test of this team's zones and repo folder, run again at the
validated commit.

Measures: whether each integration-group test passes at the commit Stage 6 validates. Threshold: no failing step
(every step exits 0). Source: R-29 item 3 (Bob, 2026-11-12: "a validation test is the full drive: all the
integration tests again as a safety net, then a harness ..."); S-15 and team codeteam #1226 (D396): the rerun is
this repo's validation test, not a change to Stage 6's validate-suite.

validate-suite runs this file under CODETEAM_TEST_GROUP=validation; each step here runs under group integration
(CODETEAM_TEST_GROUP and GROUP), as Stage 2 does, so the integration-only tests are not skipped. The steps:
- tests/integration as Stage 2's repo step runs it (bin/codeteam-land repo_test_steps): pytest over the folder when
  it holds pytest files, then each other .py as `python3 <file>` and each .sh as `sh <file>`;
- each zone folder as Stage 2's zone step runs it (`zone-tool test-one DIR=<folder>`, bin/zone-tool _test_one_plan):
  pytest over the folder when it holds pytest files, then each .sh in its tests folder (the folder itself when it
  is named tests) with bash, run.sh excepted, then each script directly in that tests folder's integration
  folder (a .py not named as a pytest file with python3, a .sh with bash; D501) (ZONE_FOLDERS).
A failing step does not stop the rest, so one run reports every failure. Before running, it checks that every file
that gates on group integration (a .py in the Python form, GATE; a .sh reading ${CODETEAM_TEST_GROUP:-...},
SH_GATE) is a file the steps run (or under NOT_THIS_TEAMS, or in GATE_AS_DATA), so integration tests in a new place cannot drop out of
the rerun unseen.
"""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO_FOLDER = "tests/integration"
# The zone folders Stage 2 tests for this team's zones (its "tests <zone> (<folder>)" steps): cli's tests/runtime,
# v2's v2 and zone's zone.
ZONE_FOLDERS = ("tests/runtime", "v2", "zone")
# Integration tests in folders no lane of this team owns and Stage 2 never runs (model/: no lane in
# teams/codeteam-jj.toml).
NOT_THIS_TEAMS = ("model/",)
# Files whose text holds the integration gate only as quoted test data, not as their own gate: unit tests of code
# that reads gates. tests/unit/test_codeteam_test_moves.py: production's pure ZUT of codeteam_test_moves (D576),
# whose cases pass gate lines as strings (validation#19 at 094e2bb3).
GATE_AS_DATA = ("tests/unit/test_codeteam_test_moves.py",)
SKIP_DIRS = {".git", ".jj", ".codegraph", "__pycache__", "node_modules", ".pytest_cache"}
GATE = re.compile(r"CODETEAM_TEST_GROUP[^\n]{0,40}[!=]=\s*[\"']integration[\"']")
SH_GATE = re.compile(r"\$\{CODETEAM_TEST_GROUP:-")


def repo_steps(folder: str) -> list[tuple[str, list[str]]]:
    """Stage 2's rule for a repo test folder (bin/codeteam-land repo_test_steps), as argument lists."""
    path = ROOT / folder
    scripts = sorted(p.name for p in [*path.glob("*.py"), *path.glob("*.sh")]
                     if p.is_file() and p.name not in ("conftest.py", "__init__.py"))
    pytest_files = {n for n in scripts if fnmatch.fnmatch(n, "test_*.py") or fnmatch.fnmatch(n, "*_test.py")}
    steps = [(f"pytest {folder}", [sys.executable, "-m", "pytest", "-q", folder])] if pytest_files else []
    for name in scripts:
        if name in pytest_files:
            continue
        rel = f"{folder}/{name}"
        steps.append((rel, [sys.executable, rel] if name.endswith(".py") else ["sh", rel]))
    return steps


def has_py_tests(path: Path) -> bool:
    """Whether pytest finds a test file below path (bin/zone-tool _has_py_tests)."""
    for _, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        if any(fnmatch.fnmatch(f, "test_*.py") or fnmatch.fnmatch(f, "*_test.py") for f in files):
            return True
    return False


def zone_steps(folder: str) -> list[tuple[str, list[str]]]:
    """Stage 2's zone step for one folder (bin/zone-tool _test_one_plan for a DIR), as argument lists."""
    path = ROOT / folder
    if not path.is_dir():
        return []
    steps = []
    if has_py_tests(path):
        steps.append((f"pytest {folder}", [sys.executable, "-m", "pytest", "-q", folder]))
    shdir = path if path.name == "tests" else path / "tests"
    for sh in sorted(shdir.glob("*.sh")) if shdir.is_dir() else []:
        if sh.is_file() and sh.name != "run.sh":
            rel = sh.relative_to(ROOT).as_posix()
            steps.append((rel, ["bash", rel]))
    return steps + kind_folder_steps(shdir / "integration")


def kind_folder_steps(kind_dir: Path) -> list[tuple[str, list[str]]]:
    """The integration kind folder of a zone folder's own tests folder (zone/tests/integration for zone): each script
    directly in it, as zone-tool runs it in the integration group (production D501, KIND_FOLDERS; V55-23 moved the
    landing tool's land-*.py scripts there): a .sh with bash, a .py not named as a pytest file with python3. A pytest
    file there is in zone_steps' pytest step; run.sh, conftest.py and __init__.py never run."""
    steps = []
    for f in sorted(kind_dir.iterdir()) if kind_dir.is_dir() else []:
        if not f.is_file() or f.name in ("run.sh", "conftest.py", "__init__.py"):
            continue
        rel = f.relative_to(ROOT).as_posix()
        if f.suffix == ".sh":
            steps.append((rel, ["bash", rel]))
        elif f.suffix == ".py" and not (fnmatch.fnmatch(f.name, "test_*.py") or fnmatch.fnmatch(f.name, "*_test.py")):
            steps.append((rel, [sys.executable, rel]))
    return steps


def gated_files() -> list[str]:
    """Every .py and .sh in the repo that gates tests on group integration, repo-relative."""
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            gate = GATE if name.endswith(".py") else SH_GATE if name.endswith(".sh") else None
            if gate is None:
                continue
            path = Path(dirpath) / name
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if gate.search(text):
                found.append(path.relative_to(ROOT).as_posix())
    return sorted(found)


def all_steps() -> list[tuple[str, list[str]]]:
    return repo_steps(REPO_FOLDER) + [step for folder in ZONE_FOLDERS for step in zone_steps(folder)]


def uncovered(files: list[str], steps: list[tuple[str, list[str]]]) -> list[str]:
    """The gated files no step runs. A .py is run when a step runs it as a script, or when it lies under a folder a
    step runs pytest over and pytest takes it by name: a test file (test_*.py, *_test.py, pytest's default
    python_files; the repo sets no other) or conftest.py, whose gate marks the tests pytest collects beside it. A
    .sh is run only when a step runs it."""
    scripts = {argv[-1] for _, argv in steps if argv[-1].endswith((".py", ".sh"))}
    pytest_roots = [argv[-1].rstrip("/") + "/" for _, argv in steps if argv[1:3] == ["-m", "pytest"]]

    def pytest_takes(f: str) -> bool:
        name = Path(f).name
        return (fnmatch.fnmatch(name, "test_*.py") or fnmatch.fnmatch(name, "*_test.py") or name == "conftest.py") \
            and any(f.startswith(r) for r in pytest_roots)
    return [f for f in files
            if f not in scripts
            and not pytest_takes(f)
            and not f.startswith(NOT_THIS_TEAMS)
            and f not in GATE_AS_DATA]


def main() -> int:
    if os.environ.get("CODETEAM_TEST_GROUP", "unit") != "validation":
        print("SKIP integration-rerun: validation group only; run with CODETEAM_TEST_GROUP=validation")
        return 0
    steps = all_steps()
    missing = uncovered(gated_files(), steps)
    if missing:
        print("FAIL integration-rerun: integration-group tests outside every folder this rerun runs (add the folder "
              "to ZONE_FOLDERS, or the path to NOT_THIS_TEAMS with the reason):")
        print("\n".join(f"  {f}" for f in missing))
        return 1
    env = dict(os.environ, CODETEAM_TEST_GROUP="integration", GROUP="integration")
    failed = []
    started = time.monotonic()
    for name, argv in steps:
        t0 = time.monotonic()
        rc = subprocess.run(argv, cwd=ROOT, env=env).returncode
        print(f"{'PASS' if rc == 0 else 'FAIL'} {name} (exit {rc}, {time.monotonic() - t0:.0f} s)", flush=True)
        if rc != 0:
            failed.append(name)
    total = time.monotonic() - started
    if failed:
        print(f"FAIL integration-rerun: {len(failed)} of {len(steps)} steps failed ({total:.0f} s): {', '.join(failed)}")
        return 1
    print(f"all passed  integration-rerun: {len(steps)} steps ({total:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
