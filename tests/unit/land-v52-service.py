#!/opt/homebrew/bin/python3 -u
"""Contracts for reinstalling the landing team's launchd services. The unit test (ZUT, rule 11): where codeteam-land
loads share/codeteam_launchd from. The tests that run the real reinstall in share/codeteam_launchd through
launchd_reinstall and service install, with launchctl and sleep faked, are in tests/integration/land-v52-service.py
(Orc-Codeteam-jj #4332, D479)."""
import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
ROOT = Path(__file__).resolve().parents[2]
cl = setup.load_entry("cl_service", run={"stdout": "", "stderr": "", "returncode": 0})


def test_imports_launchd_from_own_checkout():
    with tempfile.TemporaryDirectory() as tmp:
        share = Path(tmp) / "share"
        share.mkdir()
        (share / "codeteam_launchd.py").write_text("DECOY = True\n")
        cwd = os.getcwd()
        try:
            os.chdir(tmp)
            with (patch.dict(sys.modules), patch.object(sys, "path", list(sys.path)),
                  patch.object(sys, "path_importer_cache", {})):
                sys.modules.pop("codeteam_launchd", None)
                module = setup.load_entry("cl_service_checkout_test",
                                          run={"stdout": "", "stderr": "", "returncode": 0})
                assert Path(module.codeteam_launchd.__file__).resolve() == ROOT / "share" / "codeteam_launchd.py"
                assert not hasattr(module.codeteam_launchd, "DECOY")
        finally:
            os.chdir(cwd)


if __name__ == "__main__":
    tests = unittest.TestSuite(unittest.FunctionTestCase(value, description=name)
                               for name, value in list(globals().items()) if name.startswith("test_"))
    result = unittest.TextTestRunner(verbosity=2).run(tests)
    if not result.wasSuccessful():
        raise SystemExit(1)
    print("all passed")
