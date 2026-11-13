#!/usr/bin/env python3
"""The full drive's safety net: every integration test of this repo, run again at the validated commit.

Measures: whether each integration-group test passes at the commit Stage 6 validates. Threshold: no failing step
(every step exits 0). Source: R-29 item 3 (Bob, 2026-11-12: "a validation test is the full drive: all the
integration tests again as a safety net, then a harness ..."); S-15 and team codeteam #1226 (D396): the rerun is
this repo's validation test, not a change to Stage 6's validate-suite.

validate-suite runs this file under CODETEAM_TEST_GROUP=validation; each step here runs under group integration
(CODETEAM_TEST_GROUP and GROUP), as Stage 2 does, so the integration-only tests are not skipped. The steps:
- tests/integration as Stage 2's repo step runs it (bin/codeteam-land repo_test_steps): pytest over the folder when
  it holds pytest files, then each other .py as `python3 <file>` and each .sh as `sh <file>`;
- pytest over each zone folder that holds integration-group tests (ZONE_FOLDERS).
A failing step does not stop the rest, so one run reports every failure. Before running, it checks that every file
that gates on group integration sits in a folder it runs (or under NOT_THIS_TEAMS), so a new folder of integration
tests cannot drop out of the rerun unseen.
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
# Zone folders holding integration-group tests (each gates them on CODETEAM_TEST_GROUP=integration): cli's
# tests/runtime, v2's tests (its conftest marker and v2/tests/integration), zone's zone/tests/integration.
ZONE_FOLDERS = ("tests/runtime", "v2/tests", "zone/tests/integration")
# Integration tests in folders no lane of this team owns and Stage 2 never runs (model/: no lane in
# teams/codeteam-jj.toml).
NOT_THIS_TEAMS = ("model/",)
SKIP_DIRS = {".git", ".jj", ".codegraph", "__pycache__", "node_modules", ".pytest_cache"}
GATE = re.compile(r"CODETEAM_TEST_GROUP[^\n]{0,40}[!=]=\s*[\"']integration[\"']")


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


def gated_files() -> list[str]:
    """Every .py in the repo that gates tests on group integration, repo-relative."""
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if not name.endswith(".py"):
                continue
            path = Path(dirpath) / name
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if GATE.search(text):
                found.append(path.relative_to(ROOT).as_posix())
    return sorted(found)


def uncovered(files: list[str]) -> list[str]:
    roots = (REPO_FOLDER, *ZONE_FOLDERS)
    return [f for f in files
            if not any(f.startswith(r.rstrip("/") + "/") for r in roots)
            and not f.startswith(NOT_THIS_TEAMS)]


def main() -> int:
    if os.environ.get("CODETEAM_TEST_GROUP", "unit") != "validation":
        print("SKIP integration-rerun: validation group only; run with CODETEAM_TEST_GROUP=validation")
        return 0
    missing = uncovered(gated_files())
    if missing:
        print("FAIL integration-rerun: integration-group tests outside every folder this rerun runs (add the folder "
              "to ZONE_FOLDERS, or to NOT_THIS_TEAMS with the reason):")
        print("\n".join(f"  {f}" for f in missing))
        return 1
    env = dict(os.environ, CODETEAM_TEST_GROUP="integration", GROUP="integration")
    steps = repo_steps(REPO_FOLDER) + [(f"pytest {f}", [sys.executable, "-m", "pytest", "-q", f])
                                       for f in ZONE_FOLDERS if (ROOT / f).is_dir()]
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
