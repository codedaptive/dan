#!/usr/bin/env python3
"""cmd_land's real SIGTERM/finally/handler interface.
The harness (`cl`, `team`) is the unit file's, loaded here by path; checks are faked."""
import importlib.machinery
import importlib.util
import io
import os
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_v52_sets_unit", str(ROOT / "tests" / "unit" / "land-v52-sets.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
unit = importlib.util.module_from_spec(spec)
loader.exec_module(unit)
cl = unit.cl
team = unit.team


class StoppedLand(unittest.TestCase):
    """SIGTERM ends a land as an exit, so its finally blocks restore the set's first tree and save every record
    (Orc-Moot #4053, D382). The checks are faked; the signal is real, sent to this process."""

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
            cl.cmd_land(team(), args)
        self.assertEqual((ex.exception.code, ran), (143, ["finally"]))
        self.assertIn("stopped (SIGTERM)", err.getvalue())
        self.assertIs(signal.getsignal(signal.SIGTERM), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
