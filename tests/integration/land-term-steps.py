#!/opt/homebrew/bin/python3 -u
"""An interrupted concurrent step run stops its running steps instead of waiting for them (Orc-Moot #4053, D382: a land
stopped by SIGTERM raised SystemExit, and the thread pool's shutdown would have waited for every running build before
the set's first tree was restored). Real processes in a temp folder: one step sleeps, the other ends at once, and the
first result interrupts the run."""
import importlib.machinery
import importlib.util
import os
import shlex
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = tempfile.TemporaryDirectory(prefix="land-term-steps-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
(SEED_ROOT / "home").mkdir(parents=True)
loader = importlib.machinery.SourceFileLoader("cl_term_steps", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
sys.dont_write_bytecode = True
loader.exec_module(cl)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def test_an_interrupted_run_stops_the_running_step():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        d = Path(folder) / "fixture"
        shutil.copytree(SEED_ROOT, d)
        pidfile, done = d / "slow.pid", d / "slow.done"
        pidpath, donepath = shlex.quote(str(pidfile)), shlex.quote(str(done))
        # Observe the real child's readiness before interrupting; scheduling is not an assertion.
        steps = [("slow", f"echo $$ > {pidpath}; sleep 20 && touch {donepath}"),
                 ("quick", f"while [ ! -s {pidpath} ]; do sleep 0.01; done")]
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(HOME=str(d / "home"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        def interrupt(result):
            raise SystemExit(143)

        try:
            cl.step_results(str(d), steps, env, on_result=interrupt)
        except SystemExit as e:
            assert e.code == 143, e.code
        else:
            raise AssertionError("the run was not interrupted")
        pid = int(pidfile.read_text())
        for _ in range(100):            # the group was signalled before the pool's shutdown; it is reaped by then
            if not alive(pid):
                break
            time.sleep(0.1)
        assert not alive(pid), f"the slow step {pid} still runs"
        assert not done.exists(), "the run waited for the slow step to finish instead of stopping it"


if __name__ == "__main__":
    test_an_interrupted_run_stops_the_running_step()
    print("ok   an interrupted concurrent run stops its running step")
