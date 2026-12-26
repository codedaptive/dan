"""run_planned: zone-tool test-one (lib/dan/zone/cmd_test_one.py) runs its planned tests from the repo root and reports them.

Planned pytest files run as one process per folder, since pytest's prepend import mode cannot import two modules of one
name in one interpreter. The files of one batch share sys.modules, sys.path, os.environ and module globals.
"""
import os
import shlex
import sys
from pathlib import Path

from dan.failures.words import failure_words
from dan.paths.env_name import env_name
from dan.zone.cargo_test_file_command import cargo_test_file_command
from dan.zone.constants import REFUSED
from dan.zone.refused_text import refused_text
from dan.zone.run_group import test_group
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


def _landing_selector(*, ports) -> str | None:
    if ports.env.get(env_name("CODETEAM_LANDING")) != "1":
        return None
    return ports.env.get(env_name("CODETEAM_RIT_SELECTOR"), "").strip()


def _command(kind: str, paths: list[str], pytest: list[str], py: str, root: Path, *, ports) -> list[str] | None:
    if kind == "cargo":
        selector = _landing_selector(ports=ports)
        return cargo_test_file_command(root, Path(paths[0]), selector=selector, landing=selector is not None,
                                       ports=ports)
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


def _cargo_refusal(cargo_ran: list[bool], target: str, *, ports) -> str | None:
    selector = _landing_selector(ports=ports)
    if selector is None or test_group(ports.env) == "unit" or not cargo_ran or any(cargo_ran):
        return None
    why = f": the selector {selector} filtered out every test" if selector else ""
    return refused_text(f"the cargo targets of {target} ran no test{why}.")


def _finish(ok: int, failed: list[str], no_runs: list[tuple[str, int, float]], pytest_ran: bool, target: str,
            refusal: str | None) -> int:
    real_failures = len(failed)
    for label, rc, seconds in [] if pytest_ran else no_runs:
        failed.append(label)
        print(f"FAIL {label} (exit {rc}, ran no test, {seconds:.1f} s)")
    if ok or failed:
        print(f"test-one: {ok} legs ok, {len(failed)} failed" + (": " + " ".join(failed) if failed else ""))
    elif not refusal:
        print(f"test-one: {target}: no tests")
    if real_failures:
        return 1
    if refusal:
        print(refusal, file=sys.stderr)
        return REFUSED
    return NO_RUN if failed else 0


def run_planned(runs: list[tuple[str, str]], pytest: list[str], py: str, root: Path, env: dict[str, str],
                target: str, *, ports) -> int:
    """Run the planned (kind, path) legs in planned order: one pytest process per folder's files (a file whose
    basename its folder's batch already holds runs alone), every other run one each."""
    ok, failed, no_runs, pytest_ran, cargo_ran = 0, [], [], False, []
    for kind, paths in _legs(runs):
        cmd = _command(kind, paths, pytest, py, root, ports=ports)
        if cmd is None:
            failed.append(paths[0])
            print(f"FAIL {paths[0]} (not a cargo test file)")
            continue
        print(f"test-one: run {shlex.join(cmd)}", flush=True)
        rc, lines, seconds = _run_leg(kind, cmd, root, env, ports=ports)
        counts = _counts(kind, rc, lines, ports=ports)
        if kind == "cargo":
            cargo_ran.append(counts)
        if not counts:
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
    return _finish(ok, failed, no_runs, pytest_ran, target, _cargo_refusal(cargo_ran, target, ports=ports))
