#!/usr/bin/env python3
"""cmd_land joins real SIGTERM delivery to exit/finally execution and handler restoration.
The checks and migration precondition are faked; queue admission uses an independent copied fixture."""
import importlib.machinery
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SEED = tempfile.TemporaryDirectory(prefix="land-sets-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
for name in ("home", "queue"):
    (SEED_ROOT / name).mkdir(parents=True, exist_ok=True)


def environment(root: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(root / "home"), CODETEAM_QUEUE_DIR=str(root / "queue"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


loader = importlib.machinery.SourceFileLoader("cl_sets_integration", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, environment(SEED_ROOT), clear=True):
    loader.exec_module(cl)


class StoppedLand(unittest.TestCase):
    """SIGTERM exits through the interrupted check's finally and restores the prior signal handler
    (Orc-Moot #4053, D382). No tree merge or record save is exercised by this case."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name)
        self.addCleanup(folder.cleanup)
        root = Path(folder.name) / "fixture"
        shutil.copytree(SEED_ROOT, root)
        self.enterContext(patch.dict(os.environ, environment(root), clear=True))
        self.enterContext(patch.object(cl, "v54_unmoved", return_value=False))
        self.team = SimpleNamespace(manifest=root / "team.toml")

    def test_sigterm_mid_check_exits_143_after_the_finally_blocks_and_restores_the_handler(self):
        import signal
        before, ran = signal.getsignal(signal.SIGTERM), []

        def stopped_mid_check(team_, a, names):
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                cl.time.sleep(5)
            finally:
                ran.append("finally")

        args = SimpleNamespace(wo="one", with_=["two"], untested=False)
        with patch.object(cl, "check_and_queue", side_effect=stopped_mid_check), \
                redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as ex:
            cl.cmd_land(self.team, args)
        self.assertEqual((ex.exception.code, ran), (143, ["finally"]))
        self.assertIn("stopped (SIGTERM)", err.getvalue())
        self.assertIs(signal.getsignal(signal.SIGTERM), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
