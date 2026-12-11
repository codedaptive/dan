# folder_at_once: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# Runs the (path, argv) pairs in argv[2] at most int(argv[1]) at a time, each with its output in its own file, and
# prints a `done:` line as each ends, so the output grows while scripts finish (the hang rule counts output). Then it
# prints each output under a header in script order and, last, one line per failing script: step_results keeps only
# a step's last 30 lines, so the failing names must close the output. Exits 1 on any failure, never 124 (HUNG).
_RUN_ALL = """
import json, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
jobs, runs = int(sys.argv[1]), json.loads(sys.argv[2])
with tempfile.TemporaryDirectory() as tmp:
    def run(index):
        with open(Path(tmp) / str(index), "w") as log:
            code = subprocess.call(runs[index][1], stdout=log, stderr=subprocess.STDOUT)
        print(f"done: {runs[index][0]} (exit {code})", flush=True)
        return code
    with ThreadPoolExecutor(jobs) as pool:
        codes = list(pool.map(run, range(len(runs))))
    for index, (path, _) in enumerate(runs):
        print(f"== {path}")
        print((Path(tmp) / str(index)).read_text(errors="replace").rstrip("\\n"))
failed = [(path, code) for (path, _), code in zip(runs, codes) if code]
for path, code in failed:
    print(f"failed: {path} (exit {code})")
sys.exit(1 if failed else 0)
"""


def folder_at_once(tree: str | Path, folder: str, group: str) -> list[tuple[str, str]]:
    """One step running the folder's top-level .py and .sh scripts (not conftest.py or __init__.py), each as its own
    process, at most os.cpu_count() at a time, with CODETEAM_TEST_GROUP and GROUP set to group; none, no step (SPEC-tatertot-stage6 6.3)."""
    path = Path(tree) / folder
    if not path.is_dir():
        return []
    names = sorted(p.name for p in [*path.glob("*.py"), *path.glob("*.sh")]
                   if p.is_file() and p.name not in ("conftest.py", "__init__.py"))
    if not names:
        return []

    def argv(name: str) -> list[str]:
        script = str(Path(folder) / name)
        if fnmatch.fnmatch(name, "test_*.py") or fnmatch.fnmatch(name, "*_test.py"):
            return ["python3", "-m", "pytest", "-q", script]
        return ["python3" if name.endswith(".py") else "sh", script]

    runs = json.dumps([[str(Path(folder) / name), argv(name)] for name in names])
    command = f"python3 -c {shlex.quote(_RUN_ALL)} {os.cpu_count() or 1} {shlex.quote(runs)}"
    # zone-tool test runs it in place, outside the build queue, under the shared hang rule: its `zone-test: HUNG`
    # line and exit 124 are what step_outcome reads as HUNG. The group is set on zone-tool itself, so its record
    # names the group, and the scripts inherit it.
    return [(f"{group} tests ({folder})",
             f"CODETEAM_TEST_GROUP={shlex.quote(group)} GROUP={shlex.quote(group)} "
             f"{shlex.quote(str(HERE / 'zone-tool'))} test --key {shlex.quote(f'validate {folder} test-group={group}')}"
             f" -- sh -c {shlex.quote(command)}")]
