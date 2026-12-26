"""run_planned: zone-tool test-one (lib/dan/zone/cmd_test_one.py) runs its planned tests from the repo root and reports them.

Planned pytest files (a "py" path ending in ".py") run as one pytest process per folder's files: each folder's files
form one leg, placed where that folder's first file was planned, files in planned order. Same-named planned files
in different folders never share a process, since pytest's prepend import mode cannot import two modules of one name in
one interpreter. A file whose basename is already in its folder's batch (tests/unit/./test_a.py after
tests/unit/test_a.py, the same file spelled twice) runs alone at its own place. The files of a batch share one
interpreter, as in a plain `pytest <folder>` run: sys.modules, sys.path, os.environ and module globals carry over
between them. One file runs as `<pytest> <file>`; two or more as `<pytest> --continue-on-collection-errors <files>`,
so one file that fails to import does not hide the rest. A "py" folder is its own pytest run, a "script" run
`<python> <path>`, a "cargo" run the command built by cargo_test_file_command, and anything else `bash <path>`,
in planned order. Cargo output streams like pytest. An all-zero cargo run counts as no tests; a file that builds
no command reports `FAIL <path> (not a cargo test file)`.

Each run is one leg; a leg that counts prints one ok or FAIL line, ending with its wall seconds so a slow report can
be put down to a leg, then one summary line whose totals count legs, not tests. A pytest leg that ran no test
(lane_leg_ran: exit 5, or exit 0 with output that says no test ran, such as every test skipped) prints neither, with
one exception judged over the whole run: when a filter deselected every test of some pytest legs (lane_leg_no_run)
and no pytest leg of the run ran a test, each such leg prints `FAIL <paths> (exit <rc>, ran no test, <s> s)` after
the legs and counts as failed. A filter that matched tests elsewhere in the run narrowed it; one that matched none
ran nothing, which proves nothing. A leg whose every test skipped stays no tests, a plain skip as well as a skipif on
CCDAN_TEST_GROUP (how a test keeps out of another group's run): the output does not tell them apart. pytest's
output is echoed line by line as it arrives, so the parent's hang watch sees it move. A batch of files is labelled by
its file count, or when it fails by the files its FAILED and ERROR lines name (its file count when none do).
"""
import os
import shlex
from pathlib import Path

from dan.failures.words import failure_words
from dan.paths.env_name import env_name
from dan.zone.cargo_test_file_command import cargo_test_file_command
from dan.zone.run_stream_leg import stream_leg

NO_RUN = 6


def _legs(runs: list[tuple[str, str]]) -> list[tuple[str, list[str]]]:
    """(kind, paths) per process in planned order: one leg per folder's pytest files at its first file's place, and a
    file whose basename is already in its folder's batch in a leg of its own at its own place."""
    legs, batches = [], {}
    for kind, rel in runs:
        if kind != "py" or not rel.endswith(".py"):
            legs.append((kind, [rel]))
            continue
        folder, name = os.path.split(os.path.normpath(rel))
        if folder not in batches:
            batches[folder] = []
            legs.append((kind, batches[folder]))  # the leg holds the batch list, so later files of the folder join it
        if name in {os.path.basename(f) for f in batches[folder]}:
            legs.append((kind, [rel]))
        else:
            batches[folder].append(rel)
    return legs


def _command(kind: str, paths: list[str], pytest: list[str], py: str, root: Path, *, ports) -> list[str] | None:
    if kind == "cargo":
        landing = ports.env.get(env_name("CODETEAM_LANDING")) == "1"
        selector = ports.env.get(env_name("CODETEAM_RIT_SELECTOR"), "").strip() if landing else None
        return cargo_test_file_command(root, Path(paths[0]), selector=selector, landing=landing, ports=ports)
    if kind != "py":
        return [py, *paths] if kind == "script" else ["bash", *paths]
    return [*pytest, *(["--continue-on-collection-errors"] if len(paths) > 1 else []), *paths]


def _counts(kind: str, rc: int, lines: list[str], *, ports) -> bool:
    if kind == "py":
        return ports.rules.lane_leg_ran(rc, lines)
    if kind == "cargo" and rc == 0:
        return not ports.rules.lane_ran_no_tests(lines)
    return True


def _label(paths: list[str], rc: int, lines: list[str]) -> str:
    """The leg's one path; for a batch its file count, or, when it failed, the files its FAILED and ERROR lines name
    (its file count when none do), read with terminal colour stripped (pytest colours them under PY_COLORS or
    FORCE_COLOR)."""
    if len(paths) == 1:
        return paths[0]
    named = {}
    if rc != 0:
        for line in lines:
            for path in failure_words(line, pytest_only=True) or []:
                named[path] = None
    return " ".join(named) or f"{len(paths)} pytest files"


def _run_leg(kind: str, cmd: list[str], root: Path, env: dict[str, str], *, ports) -> tuple[int, list[str], float]:
    """Run one leg; its exit code, the lines a streamed leg printed, and its wall seconds."""
    start = ports.clock.monotonic()
    if kind in ("py", "cargo"):
        rc, lines = stream_leg(cmd, root, env, ports=ports)
    else:
        rc, lines = ports.proc.run(cmd, cwd=root, env=env, capture="inherit", stdin=None).returncode, []
    return rc, lines, ports.clock.monotonic() - start


def _finish(ok: int, failed: list[str], no_runs: list[tuple[str, int, float]], pytest_ran: bool, target: str) -> int:
    """Print the no-run FAIL lines (only when no pytest leg ran a test) and the summary; run_planned's exit code."""
    real_failures = len(failed)
    for label, rc, seconds in [] if pytest_ran else no_runs:
        failed.append(label)
        print(f"FAIL {label} (exit {rc}, ran no test, {seconds:.1f} s)")
    if not ok and not failed:
        print(f"test-one: {target}: no tests")
        return 0
    print(f"test-one: {ok} legs ok, {len(failed)} failed" + (": " + " ".join(failed) if failed else ""))
    return 1 if real_failures else NO_RUN if len(failed) else 0


def run_planned(runs: list[tuple[str, str]], pytest: list[str], py: str, root: Path, env: dict[str, str],
                target: str, *, ports) -> int:
    """Run the planned (kind, path) legs in planned order: one pytest process per folder's files (a file whose
    basename its folder's batch already holds runs alone), every other run one each. Prints one ok or FAIL line for
    each leg that counts with the leg's wall seconds, then the totals of legs ok and failed. A pytest leg that ran no
    test prints neither; when no pytest leg ran a test, each whose tests a filter deselected to none prints a "ran no
    test" FAIL line after the legs and joins the failed list. Returns 1 if any leg failed for another reason, else
    NO_RUN if no pytest leg ran a test and some leg is such a no-run, else 0 (also when nothing counted, after "no
    tests")."""
    ok, failed, no_runs, pytest_ran = 0, [], [], False
    for kind, paths in _legs(runs):
        cmd = _command(kind, paths, pytest, py, root, ports=ports)
        if cmd is None:
            failed.append(paths[0])
            print(f"FAIL {paths[0]} (not a cargo test file)")
            continue
        print(f"test-one: run {shlex.join(cmd)}", flush=True)
        rc, lines, seconds = _run_leg(kind, cmd, root, env, ports=ports)
        if not _counts(kind, rc, lines, ports=ports):
            if kind == "py" and ports.rules.lane_leg_no_run(rc, lines):
                no_runs.append((" ".join(dict.fromkeys(path.split("::")[0] for path in paths)), rc, seconds))
            continue
        pytest_ran |= kind == "py"
        label = _label(paths, rc, lines)
        if rc == 0:
            ok += 1
            print(f"ok   {label} ({seconds:.1f} s)")
        else:
            failed.append(label)
            print(f"FAIL {label} (exit {rc}, {seconds:.1f} s)")
    return _finish(ok, failed, no_runs, pytest_ran, target)
