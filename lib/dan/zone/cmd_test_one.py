"""zone-tool test-one <DIR>: run the tests in one folder or file, from the repo root (on a ccjin team, its checks).

Over 150 lines: cmd_test_one's docstring is test-one's whole contract, which zone/docs/INTERFACE.md mirrors."""
import os
import sys
from functools import partial
from pathlib import Path

from dan.zone._kind_runs import _kind_runs
from dan.zone._pytest_args import _pytest_args
from dan.zone._pytest_files import _pytest_files
from dan.zone.ccjin_checks import ccjin_test
from dan.zone.ccjin_command_run import ccjin_command_run
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.ccjin_nested import inside_run
from dan.zone.ccjin_run_log import ccjin_run_log
from dan.zone.ccjin_widen_call import ccjin_widen_call
from dan.zone.comma_dir_refused import comma_dir_refused
from dan.zone.is_zone_target import is_zone_target
from dan.zone.jin_team import jin_version
from dan.zone.lane_run_tmpdir import lane_run_tmpdir
from dan.zone.narrowed_no_run import narrowed_no_run
from dan.zone.narrowed_zone_refused import narrowed_zone_refused
from dan.zone.plan import plan_tests
from dan.zone.proof import prove
from dan.zone.run_group import test_group
from dan.zone.run_planned import run_planned
from dan.zone.storage import is_dir
from dan.zone.swift_suites import run_swift, swift_plan
from dan.zone.whole_set_refused import whole_set_refused
from dan.zone.zone_python import zone_python

# Every pytest leg reports each test's setup, call and teardown seconds, however short, so the record can give the
# seconds per test file (zone-tool test's file_seconds); zone-tool test keeps these lines out of its tail and stdout.
# --rootdir=. sets the rootdir to the repo root (test-one's cwd), so nodeids are repo-relative whatever config file
# may appear; with none, it is the rootdir pytest picks anyway (the common ancestor of its paths and its cwd), so
# conftest.py files still load from the repo root down.
DURATIONS = ["--durations=0", "--durations-min=0", "--rootdir=."]


def cmd_test_one(args, *, ports):
    """zone-tool test-one <DIR>: run the tests in one folder or file, from the repo root.

    With SWIFT_TEST_ARGS="--filter Suite" and no pytest filter, a package DIR runs just that suite
    in each matching unit or integration target. No match exits 6, including a SwiftPM run of zero tests.
    Otherwise a folder runs pytest once over it when it holds test_*.py or *_test.py anywhere below
    (dot folders, __pycache__, node_modules, cargo-target and .build are not searched; pytest's exit 5, no tests
    collected, or exit 0 with a summary counting only skipped tests, is not a failure), then each *.sh, sorted, in the folder
    itself when it is named tests, else in <folder>/tests/, each as `bash <file>`.
    tests/unit, tests/integration and tests/validation (REPO_TEST_FOLDERS), as a folder or inside
    one, and the same kind folders in the folder's own tests folder (zone/tests/integration for
    DIR=zone; D501), also run each script directly in them, the files the landing tool runs: a .py that is not a pytest
    file by name under pytest when it has test_ functions and no __main__ or top-level sys.exit/raise SystemExit,
    else as `python3 <file>`; a .sh under bash; each folder's only when the group
    (test_group) is its own, with one "skipped" line per folder left out.
    A .py file given as DIR runs under pytest, a .sh file under bash (with kinds by name, below, only in its kind's
    run; zone.mk's own `make zone-test-one` gives a .py or .sh test file of another named kind its kind as the group,
    so it runs), and a script in a repo test folder as above whatever the group. A file named run.sh is never run: by
    convention it is a manual runner for the folder's other tests (codeteam's tests/run.sh is slow and makes worktrees).
    A DIR holding a comma that is not an existing path is refused before any run starts, ccjin team or not: exit 2,
    one stderr line naming each comma-separated part to run on its own, nothing run.
    Next, a request folder's non-unit-group run of a folder or the repo root is refused (whole_set_refused): REFUSED on
    stderr, exit 5, nothing run, ccjin team or not; a file DIR and any run in a landing (CODETEAM_LANDING=1) are not.
    A missing path, or one with no tests (or whose runs all skipped every test), prints "no tests" and exits 0.
    An empty plan instead exits 6 when narrowed ("the filter selected no test") or, without a filter, inside
    Jin (CODETEAM_CCJIN_INNER=1, "no test, and the folder is no zone").
    A DIR that resolves to the repo root (., ./, zone/.., the root's absolute path) means
    the lane's owned paths: each colon-separated entry of CODETEAM_OWNS, glob-expanded from
    the root; an owned file runs only if it is a test by name or a script in a repo test
    folder of this run's group, and each run happens once (the pytest files it names run one process per folder; a
    repeated basename runs alone). An owned pytest file or folder whose kind (folder_kind; for a folder, its own kind)
    is a named kind other than the run's group is skipped, with or without kinds by name (plan_tests). With CODETEAM_OWNS empty or unset, the root is refused (exit 2) rather than
    passing with no tests or running the whole repo.
    With CODETEAM_KINDS_BY_NAME=1 (exactly 1 after strip; kinds_mode), the run selects its group's tests by name
    (Bob's V55-25 item 1): pytest loads dan.program.kinds with --codeteam-kind=<group>, from codeteam's lib
    folder put first on the children's PYTHONPATH, and runs only the tests under a folder named the group; a test
    under no such folder is a ZUT, run only in the unit run unless its own markers keep it out of a unit run. A .sh outside the repo test folders, found, owned or
    given as DIR, runs only when its folder names this group, or none does and it is a unit run, or it reads the
    group itself (shell_test_kind); the rest are skipped with one "skipped" line per folder and kind. A planned pytest
    file under a folder naming another kind is skipped the same way; a pytest folder under no named folder ignores
    every named folder of another kind below it (a folder of the group under one runs as a leg of its own), or is split
    into legs (_kind_runs). An owned path gets the same file skips, --ignore words and legs without it too, so the
    root's unit run collects no owned tests/integration or tests/validation; only the plugin's words need it. Without
    it, pytest runs every test it collects in the paths planned (for an owned folder, outside the ignored folders),
    every such .sh runs whatever the group, and PYTHONPATH is the inherited one.
    A PYTEST_ARGS whose shlex words are not empty (make zone-test-one PYTEST_ARGS=...) narrows the run to pytest, and
    the children's environment leaves it out. When some of its words name pytest files (a word whose path part before
    any `::` is an existing .py file, of any name, whose path resolves inside the repo root), DIR is still checked as
    above but nothing is planned: the run, in the run's group, runs those files, each file and `::` part once, in the order given, with
    the other words, as planned files run (below): one pytest process per folder's files. A named file whose folder kind
    (unit for none) is not the run's group is refused: exit 2, one stderr line naming it, its group and
    CODETEAM_TEST_GROUP=<its group> (_pytest_files). Otherwise its words join each pytest command before the
    test paths, after PYTEST_ADDOPTS's, and the planned scripts and .sh files do not run, with one line counting them
    (_pytest_args). Blank or unset, it changes nothing; one shlex cannot split is refused (exit 2).
    Python is ZONE_PYTHON, default /opt/homebrew/bin/python3. Children drop CODETEAM_* and
    HERDR_* except CODETEAM_HOME, CODETEAM_BUILD_JOBS, CODETEAM_BUILDQ_TICKET, CODETEAM_ZONE_RUN_ROOT,
    CODETEAM_LANDING and CODETEAM_RIT_SELECTOR, and get CODETEAM_TEST_GROUP set to the run's group (test_group, so
    GROUP=integration alone reaches tests that gate on CODETEAM_TEST_GROUP). They also drop MAKEFLAGS, MFLAGS,
    MAKELEVEL, MAKEOVERRIDES and DIR, so a command-line DIR=x does not reach a test that itself runs make.
    The pytest files planned (a .py given as DIR or owned) run as one pytest process per folder's files, at that folder's
    first file's place, with --continue-on-collection-errors when a process has two or more files; a file whose basename
    is already in its folder's batch runs alone; a folder, script or .sh is a process of its own. Each
    that counts ends with one ok or FAIL line carrying its wall seconds. A pytest run that ran no test prints
    neither, except a planned file leg a -k or -m filter deselected to none: `FAIL <files> (exit <rc>, ran no test,
    <s> s)`, counted as failed. Tests of another group (kinds plugin, CODETEAM_RIT_SELECTOR) and all-skipped files
    stay no tests.
    The "skipped N test file(s) in <folder>" line covers every skipped planned test file there of one group: pytest
    files, scripts and .sh files alike.
    Every pytest command carries --durations=0 --durations-min=0 --rootdir=. (DURATIONS): its record gives seconds per
    file, and its nodeids are repo-relative.
    Exit 1 if any leg failed otherwise, else 6 for an empty narrowed or inner plan or when such a file leg ran
    no test (make turns it into 2; zone-tool test records FAIL, exit 1, reason "ran no test"), else 0;
    exit 5 is the whole_set_refused refusal above.
    The paths, the children's command and environment, and
    the run and its report are dan.zone.selection and dan.zone.run_planned (D526).
    The children run with their own TMPDIR, a fresh folder under the caller's (the system's when the caller's names
    no existing folder), removed when the run ends, so side-by-side runs never share pytest's basetemp. Only here, not
    in `zone-tool test`, so a build run outside test-one keeps the caller's TMPDIR: SwiftPM's build-folder locks live
    there (DECISIONS 395). sccache is not one of them: its wrapper starts it with its own fixed TMPDIR. A build a test-one child starts gets the run's folder.
    Jin 2 proves the tree after the comma and whole-set guards, ignoring selectors.
    On a Jin 1 team the direct plan also applies inside a run in this same worktree.
    Otherwise Jin selects the checks unless CODETEAM_CCJIN_INNER is "1" (the test-one inside
    the one command check ccjin_command_run runs, which takes the run above and so honours PYTEST_ARGS, and never
    starts ccjin again): the exit is ccjin_test's rc (ccjin_command_run's for a folder that is no zone) for DIR's
    checks at the level the run's group resolves to (ccjin_level; integration runs level zone, else level
    integration): 0 all proven, 1 a check failed, NO_CHECKS when the run selects no check at that level, NO_VERDICT
    for every other end. DIR the zone of an owns lane, or the repo root (ccjin_selector), names the ids the
    manifest's jin_checks lists for the level, in full; another folder zone's DIR names the ids of its own checks
    (folder_zone_checks), a file DIR runs alone (ccjin_file_run), an existing folder that is no zone
    (is_zone_target) runs `<ZONE_PYTHON or python3> <this tree's bin/zone-tool> test-one <DIR>` as one command check
    (ccjin_command_run), and a missing DIR is the folder form, `--level <level> <DIR>`.
    A narrowed zone DIR (is_zone_target, not a file) is refused before any check runs: exit 2 (NO_VERDICT).
    A ccjin run in a request folder that names check ids is first widened to the files those
    checks cover (and to the paths ccjin answers "not checked out" for), and narrowed back after (ccjin_widen_call)."""
    if len(args) != 1 or not args[0]:
        sys.exit("usage: zone-tool test-one <DIR>")
    target = args[0]
    root = Path(ports.git.root(str(ports.cwd)))
    if comma_dir_refused(root, target, ports=ports):
        return 2
    if whole_set_refused(root, target, ports=ports):
        return 5
    version = jin_version(ports.env, ports=ports)
    if version == 2:
        return prove(root, ports=ports)
    if version == 1 and ports.env.get("CODETEAM_CCJIN_INNER") != "1" and not inside_run(root, ports=ports):
        if narrowed_zone_refused(root, target, ports=ports):
            return NO_VERDICT
        call = ccjin_widen_call(partial(ccjin_run_log, ports=ports), root, ports=ports)
        if is_dir(root / target, ports=ports) and not is_zone_target(ports.env, root, target, ports=ports):
            return ccjin_command_run(root, [zone_python(ports.env), str(ports.root / "bin/zone-tool"), "test-one", target], call, ports=ports)
        return ccjin_test(root, target, test_group(ports.env), call, ports.env, ports=ports)
    paths = ports.rules.dir_paths(target, root, ports.env, matches=ports.matches, canonical=ports.files.resolve)
    if paths is None:
        return 2
    kinds = ports.rules.kinds_mode(ports.env) is not None
    _, environ, words = _pytest_args([], ports.env)
    if not words and paths == [(target, False)]:
        swift = swift_plan(root, target, ports=ports)
        if swift is not None:
            return run_swift(swift, root, target, ports=ports)
    group = test_group(ports.env)
    narrowed = _pytest_files(words, root, group, ports=ports)
    if narrowed is None:
        runs, kind_words = _planned(paths, root, group, kinds, ports=ports)
        runs, environ, words = _pytest_args(runs, ports.env)
        if (rc := narrowed_no_run(runs, target, ports=ports)) is not None:
            return rc
    else:
        runs, words = narrowed
        kind_words = []
    py = zone_python(ports.env)
    pytest, env = ports.rules.child_command({**environ, "CODETEAM_TEST_GROUP": group}, py, group, kinds)
    with lane_run_tmpdir(env, ports=ports) as run_env:
        return run_planned(runs, pytest[:6] + DURATIONS + pytest[6:] + kind_words + words, py, root, run_env, target, ports=ports)


def _planned(paths, root, group, kinds, *, ports):
    """The planned runs of DIR's paths for `group`, after printing the skipped lines, and the --ignore words
    _kind_runs gives. _kind_runs applies with kinds by name, and to owned paths without it too, so an owned folder
    that names no kind never collects a named folder of another kind (pkg's tests/integration in a unit run)."""
    runs, skipped = [], []
    for rel, owned in paths:
        r, s = plan_tests(root / rel, rel, owned, group, kinds, ports=ports)
        runs += r
        skipped += s
    # An owns list may name a folder and files in it (tests/unit and tests/unit/land-*.py): each runs once.
    runs, skipped = list(dict.fromkeys(runs)), list(dict.fromkeys(skipped))
    kind_words = []
    if kinds or any(owned for _, owned in paths):
        runs, kind_skipped, kind_words = _kind_runs(runs, root, group, ports=ports)
        skipped += kind_skipped
    other_group = {}
    for s, why in skipped:
        if why == "run.sh":
            print(f"skipped {s}: run.sh is a manual runner")
        else:
            other_group.setdefault((os.path.dirname(os.path.normpath(s)), why), []).append(s)
    for (folder, why), files in other_group.items():
        print(f"skipped {len(files)} test file(s) in {folder}: the {why} group's, and this run is {group}; "
              f"run them with CODETEAM_TEST_GROUP={why}")
    return runs, kind_words
