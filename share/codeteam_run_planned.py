"""run_planned: zone-tool test-one runs its planned tests from the repo root and reports them (D526).

A "py" run is pytest over the path, a "script" run `<python> <path>`, anything else `bash <path>`. A pytest run that
ran no test (lane_leg_ran: exit 5, or exit 0 with output that says no test ran, such as every test skipped) is not a
failure and not a pass. pytest's output is echoed line by line as it arrives, so the parent's hang watch sees it move.
"""
import shlex
import subprocess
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


def run_planned(runs: list[tuple[str, str]], pytest: list[str], py: str, root: Path, env: dict[str, str],
                target: str) -> int:
    """Run each (kind, path) in order, one ok or FAIL line each, then the totals; 1 if any failed, else 0 (also when
    nothing ran, after "no tests")."""
    passed, failed = 0, []
    for kind, rel in runs:
        cmd = {"py": [*pytest, rel], "script": [py, rel]}.get(kind, ["bash", rel])
        print(f"test-one: run {shlex.join(cmd)}", flush=True)
        if kind == "py":
            rc, lines = _run_pytest(cmd, root, env)
            if not lane_leg_ran(rc, lines):
                continue
        else:
            rc = subprocess.run(cmd, cwd=root, env=env).returncode
        if rc == 0:
            passed += 1
            print(f"ok   {rel}")
        else:
            failed.append(rel)
            print(f"FAIL {rel} (exit {rc})")
    if not passed and not failed:
        print(f"test-one: {target}: no tests")
        return 0
    print(f"test-one: {passed} passed, {len(failed)} failed" + (": " + " ".join(failed) if failed else ""))
    return 1 if failed else 0
