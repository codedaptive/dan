"""run_planned: zone-tool test-one runs its planned tests from the repo root and reports them (D526).

Every planned pytest file (a "py" path ending in ".py") runs in one pytest process, placed where the first of them was
planned, files in planned order: one process start instead of one per file. One file runs as `<pytest> <file>`; two or
more as `<pytest> --continue-on-collection-errors <files>`, so one file that fails to import does not hide the rest. A
"py" folder is its own pytest run, a "script" run `<python> <path>`, anything else `bash <path>`, in planned order.

Each run is one leg; a leg that counts prints one ok or FAIL line, ending with its wall seconds so a slow report can
be put down to a leg. A pytest leg that ran no test (lane_leg_ran: exit 5, or exit 0 with output that says no test ran, such as every test
skipped) is not a failure and not a pass. pytest's output is echoed line by line as it arrives, so the parent's hang
watch sees it move. A batch of files is labelled by its file count, or when it fails by the files its FAILED and ERROR
lines name.
"""
import shlex
import subprocess
import time
from pathlib import Path

from lane_leg_ran import lane_leg_ran


def _run_pytest(cmd: list[str], root: Path, env: dict[str, str]) -> tuple[int, list[str]]:
    """Run pytest, echoing its output as it arrives; its exit code and every line it printed."""
    lines = []
    with subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          errors="replace", bufsize=1) as proc:
        try:
            for line in proc.stdout:
                print(line, end="", flush=True)
                lines.append(line)
        except BaseException:
            proc.kill()  # first, so the exception does not wait on a running pytest in Popen.__exit__
            raise
        rc = proc.wait()
    return rc, lines


def _legs(runs: list[tuple[str, str]]) -> list[tuple[str, list[str]]]:
    """(kind, paths) per process in planned order, every pytest file in the one leg at the first file's place."""
    files = [rel for kind, rel in runs if kind == "py" and rel.endswith(".py")]
    legs, batched = [], False
    for kind, rel in runs:
        if kind != "py" or not rel.endswith(".py"):
            legs.append((kind, [rel]))
        elif not batched:
            batched = True
            legs.append((kind, files))
    return legs


def _command(kind: str, paths: list[str], pytest: list[str], py: str) -> list[str]:
    if kind != "py":
        return [py, *paths] if kind == "script" else ["bash", *paths]
    return [*pytest, *(["--continue-on-collection-errors"] if len(paths) > 1 else []), *paths]


def _label(paths: list[str], rc: int, lines: list[str]) -> str:
    """The leg's one path; for a batch its file count, or when it failed the files its FAILED and ERROR lines name."""
    if len(paths) == 1:
        return paths[0]
    named = {}
    if rc != 0:
        for line in lines:
            words = line.split()
            if line.startswith(("FAILED ", "ERROR ")) and len(words) > 1:
                named[words[1].split("::")[0]] = None  # a dict keeps each path once, in first-seen order
    return " ".join(named) or f"{len(paths)} pytest files"


def run_planned(runs: list[tuple[str, str]], pytest: list[str], py: str, root: Path, env: dict[str, str],
                target: str) -> int:
    """Run the planned (kind, path) legs (every pytest file in one leg, the rest one each, in planned order), one ok
    or FAIL line each with the leg's wall seconds, then the totals; 1 if any failed, else 0 (also when nothing ran,
    after "no tests")."""
    passed, failed = 0, []
    for kind, paths in _legs(runs):
        cmd = _command(kind, paths, pytest, py)
        print(f"test-one: run {shlex.join(cmd)}", flush=True)
        start = time.monotonic()
        if kind == "py":
            rc, lines = _run_pytest(cmd, root, env)
        else:
            rc, lines = subprocess.run(cmd, cwd=root, env=env).returncode, []
        seconds = time.monotonic() - start
        if kind == "py" and not lane_leg_ran(rc, lines):
            continue
        label = _label(paths, rc, lines)
        if rc == 0:
            passed += 1
            print(f"ok   {label} ({seconds:.1f} s)")
        else:
            failed.append(label)
            print(f"FAIL {label} (exit {rc}, {seconds:.1f} s)")
    if not passed and not failed:
        print(f"test-one: {target}: no tests")
        return 0
    print(f"test-one: {passed} passed, {len(failed)} failed" + (": " + " ".join(failed) if failed else ""))
    return 1 if failed else 0
