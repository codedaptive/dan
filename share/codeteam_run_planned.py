"""run_planned: zone-tool test-one runs its planned tests from the repo root and reports them (D526).

A "py" run is pytest over the path, a "script" run `<python> <path>`, anything else `bash <path>`. A pytest run that
ran no test is not a failure and not a pass: exit 5 (no tests collected), or exit 0 with a last output line that
pytest_only_skipped reads as all skipped. pytest's output is echoed line by line as it
arrives, so the parent's hang watch sees it move.
"""
import shlex
import subprocess
from pathlib import Path

from codeteam_pytest_only_skipped import pytest_only_skipped


def _run_pytest(cmd: list[str], root: Path, env: dict[str, str]) -> tuple[int, str | None]:
    """Run pytest, echoing its output as it arrives; its exit code and last non-blank output line (None if none)."""
    last = None
    with subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          errors="replace", bufsize=1) as proc:
        try:
            for line in proc.stdout:
                print(line, end="", flush=True)
                if line.strip():
                    last = line
        except KeyboardInterrupt:
            proc.kill()  # before the block exits, or __exit__ waits for pytest to finish
            raise
        rc = proc.wait()
    return rc, last


def run_planned(runs: list[tuple[str, str]], pytest: list[str], py: str, root: Path, env: dict[str, str],
                target: str) -> int:
    """Run each (kind, path) in order, one ok or FAIL line each, then the totals; 1 if any failed, else 0 (also when
    nothing ran, after "no tests")."""
    passed, failed = 0, []
    for kind, rel in runs:
        cmd = {"py": [*pytest, rel], "script": [py, rel]}.get(kind, ["bash", rel])
        print(f"test-one: run {shlex.join(cmd)}", flush=True)
        if kind == "py":
            rc, last = _run_pytest(cmd, root, env)
            # pytest ran no test (none collected, or all skipped): no tests, not a failure
            if rc == 5 or (rc == 0 and last is not None and pytest_only_skipped(last)):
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
