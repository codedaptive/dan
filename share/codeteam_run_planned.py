"""run_planned: zone-tool test-one runs its planned tests from the repo root and reports them (D526).

A "py" run is pytest over the path, a "script" run `<python> <path>`, anything else `bash <path>`. A pytest run that
ran no test is not a failure and not a pass: exit 5 (no tests collected), or exit 0 with a summary line that counts
only skipped tests (deselected and warnings do not count as a run). pytest's output is echoed line by line as it
arrives, so the parent's hang watch sees it move.
"""
import re
import shlex
import subprocess
from pathlib import Path

# pytest's last line, e.g. "89 skipped in 1.20s" or "===== 3 skipped, 2 deselected, 1 warning in 0.10s =====".
SUMMARY = re.compile(r"^=*\s*(\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b")
RAN = {"passed", "failed", "error", "errors", "xfailed", "xpassed"}


def _only_skipped(line: str | None) -> bool:
    """True when the pytest summary line counts skipped tests and nothing that ran."""
    match = SUMMARY.match(line.strip()) if line else None
    if not match:
        return False
    words = {item.split()[1] for item in match.group(1).split(", ")}
    return "skipped" in words and not words & RAN


def _run_pytest(cmd: list[str], root: Path, env: dict[str, str]) -> tuple[int, str | None]:
    """Run pytest, echoing its output as it arrives; its exit code and last summary line."""
    summary = None
    with subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          errors="replace", bufsize=1) as proc:
        try:
            for line in proc.stdout:
                print(line, end="", flush=True)
                if SUMMARY.match(line.strip()):
                    summary = line
        except KeyboardInterrupt:
            proc.kill()  # before the block exits, or __exit__ waits for pytest to finish
            raise
        rc = proc.wait()
    return rc, summary


def run_planned(runs: list[tuple[str, str]], pytest: list[str], py: str, root: Path, env: dict[str, str],
                target: str) -> int:
    """Run each (kind, path) in order, one ok or FAIL line each, then the totals; 1 if any failed, else 0 (also when
    nothing ran, after "no tests")."""
    passed, failed = 0, []
    for kind, rel in runs:
        cmd = {"py": [*pytest, rel], "script": [py, rel]}.get(kind, ["bash", rel])
        print(f"test-one: run {shlex.join(cmd)}", flush=True)
        if kind == "py":
            rc, summary = _run_pytest(cmd, root, env)
            # pytest ran no test (none collected, or all skipped): no tests, not a failure
            if rc == 5 or rc == 0 and _only_skipped(summary):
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
