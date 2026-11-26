"""zone-tool test-one <DIR>: run the tests in one folder or file, from the repo root."""
import os
import sys

from codeteam_child_command import child_command
from codeteam_dir_paths import dir_paths
from codeteam_kinds_mode import kinds_mode
from codeteam_run_planned import run_planned
from lane_run_tmpdir import lane_run_tmpdir
from zone_tool._pytest_args import _pytest_args
from zone_tool._test_one_plan import _test_one_plan
from zone_tool.run_group import test_group
from zone_tool.top import top


def cmd_test_one(args):
    """zone-tool test-one <DIR>: run the tests in one folder or file, from the repo root.

    A folder runs pytest once over it when it holds test_*.py or *_test.py anywhere below
    (dot folders, __pycache__, node_modules, cargo-target and .build are not searched;
    pytest's exit 5, no tests collected, or exit 0 with a summary counting only skipped tests, is not a failure), then each *.sh, sorted, in the
    folder itself when it is named tests, else in <folder>/tests/, each as `bash <file>`.
    tests/unit, tests/integration and tests/validation (REPO_TEST_FOLDERS), as a folder or inside
    one, and the same kind folders in the folder's own tests folder (zone/tests/integration for
    DIR=zone; D501), also run each script directly in them as the landing tool does: a .py that is not a pytest
    file by name as `python3 <file>`, a .sh under bash; each folder's only when the group
    (test_group) is its own, with one "skipped" line per folder left out.
    A .py file given as DIR runs under pytest, a .sh file under bash (with kinds by name, below, only
    in its kind's run), and a script in a repo test folder as above whatever the group. A file named
    run.sh is never run:
    by convention it is a manual runner for the folder's other tests (codeteam's
    tests/run.sh is slow and makes worktrees).
    A missing path, or one with no tests (or whose runs all skipped every test), prints "no tests" and exits 0.
    A DIR that resolves to the repo root (., ./, zone/.., the root's absolute path) means
    the lane's owned paths: each colon-separated entry of CODETEAM_OWNS, glob-expanded from
    the root; an owned file runs only if it is a test by name or a script in a repo test
    folder of this run's group, and each run happens once (the pytest files it names run one process per folder; a
    repeated basename runs alone). With CODETEAM_OWNS empty or unset, the root is refused (exit 2) rather than
    passing with no tests or running the whole repo.
    With CODETEAM_KINDS_BY_NAME=1 (exactly 1 after strip; kinds_mode), the run selects its group's tests by name
    (Bob's V55-25 item 1): pytest loads codeteam_kinds_pytest with --codeteam-kind=<group>, from codeteam's share
    folder put first on the children's PYTHONPATH, and runs only the tests under a folder named the group; a test
    under no such folder is a ZUT, run only in the unit run unless its own markers keep it out of a unit run. A .sh outside the repo test folders, found, owned or
    given as DIR, runs only when its folder names this group, or none does and it is a unit run, or it reads the
    group itself (shell_test_kind); the rest are skipped with one "skipped" line per folder and kind. Without it,
    pytest runs every test it collects, every such .sh runs whatever the group, and PYTHONPATH is the inherited one.
    A PYTEST_ARGS whose shlex words are not empty (make zone-test-one PYTEST_ARGS=...) narrows the run to pytest: its
    words join each pytest command before the test paths, after PYTEST_ADDOPTS's, the children's environment leaves it out, and the planned
    scripts and .sh files do not run, with one line counting them (_pytest_args). Blank or unset, it changes nothing; one shlex cannot split is refused (exit 2).
    Python is ZONE_PYTHON, default /opt/homebrew/bin/python3. Children drop CODETEAM_* and
    HERDR_* except CODETEAM_HOME, CODETEAM_BUILD_JOBS, CODETEAM_BUILDQ_TICKET,
    CODETEAM_LANDING and CODETEAM_RIT_SELECTOR, and get CODETEAM_TEST_GROUP set to the run's group (test_group, so
    GROUP=integration alone reaches tests that gate on CODETEAM_TEST_GROUP). They also drop MAKEFLAGS, MFLAGS,
    MAKELEVEL, MAKEOVERRIDES and DIR, so a command-line DIR=x does not reach a test that itself runs make.
    The pytest files planned (a .py given as DIR or owned) run as one pytest process per folder's files, at that folder's
    first file's place, with --continue-on-collection-errors when a process has two or more files; a file whose basename
    is already in its folder's batch runs alone; a folder, script or .sh is a process of its own. Each
    that counts ends with one ok or FAIL line carrying its wall seconds (a pytest run that ran no test prints neither).
    Exit 1 if any test failed, else 0. The paths, the children's command and environment, and the run and its
    report are share/codeteam_dir_paths.py, codeteam_child_command.py and codeteam_run_planned.py (D526).
    The children run with their own TMPDIR, a fresh folder under the caller's (the system's when the caller's names
    no existing folder), removed when the run ends, so side-by-side runs never share pytest's basetemp. Only here, not
    in `zone-tool test`, so a build run outside test-one keeps the caller's TMPDIR: SwiftPM's build-folder locks live
    there (DECISIONS 395). sccache is not one of them: its wrapper starts it with its own fixed TMPDIR. A build a test-one child starts gets the run's folder."""
    if len(args) != 1 or not args[0]:
        sys.exit("usage: zone-tool test-one <DIR>")
    target = args[0]
    root = top()
    paths = dir_paths(target, root, os.environ)
    if paths is None:
        return 2
    runs, skipped, group = [], [], test_group()
    kinds = kinds_mode(os.environ) is not None
    for rel, owned in paths:
        r, s = _test_one_plan(root / rel, rel, owned, group, kinds)
        runs += r
        skipped += s
    # An owns list may name a folder and files in it (tests/unit and tests/unit/land-*.py): each runs once.
    runs, skipped = list(dict.fromkeys(runs)), list(dict.fromkeys(skipped))
    other_group = {}
    for s, why in skipped:
        if why == "run.sh":
            print(f"skipped {s}: run.sh is a manual runner")
        else:
            other_group.setdefault((os.path.dirname(os.path.normpath(s)), why), []).append(s)
    for (folder, why), files in other_group.items():
        print(f"skipped {len(files)} script(s) in {folder}: the {why} group's, and this run is {group}; "
              f"run them with CODETEAM_TEST_GROUP={why}")
    runs, environ, words = _pytest_args(runs, os.environ)
    py = os.environ.get("ZONE_PYTHON") or "/opt/homebrew/bin/python3"
    pytest, env = child_command({**environ, "CODETEAM_TEST_GROUP": group}, py, group, kinds)
    with lane_run_tmpdir(env) as run_env:
        return run_planned(runs, pytest + words, py, root, run_env, target)
