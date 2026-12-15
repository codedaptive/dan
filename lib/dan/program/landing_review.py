"""Run independent review scripts with the landing environment."""
import os

# Runs the (path, argv) pairs in argv[2] at most int(argv[1]) at a time, each with its output in its own file, and
# prints a `done:` line as each ends, so the output grows while scripts finish (the hang rule counts output). Then it
# prints each output under a header in script order and, last, one line per failing script: step_results keeps only
# a step's last 30 lines, so the failing names must close the output. Exits 1 on any failure, never 124 (HUNG).
RUN_ALL = """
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


def child_env(**changes):
    return dict(os.environ, **changes)
