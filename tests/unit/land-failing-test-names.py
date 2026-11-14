#!/opt/homebrew/bin/python3 -u
"""failing_test_names reads failing test names from a log's text, pure."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ["CODETEAM_QUEUE_DIR"] = "/nonexistent/land-queue"

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_failing_test_names", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

# The shape of moot's failing run (run/queue/20261112-031115-50b032.log), cut down.
XCODEBUILD = """\
\U00100884 Test "Authenticated redirect and wrong media are refused before their paced body" recorded an issue at \
FirstPartyPinnedExchangeTests.swift:623:13: Expectation failed: await waitUntil(responder.finished, within: 30)
\U00100884 Test "Authenticated redirect and wrong media are refused before their paced body" failed after 30.026 \
seconds with 1 issue.
\U00100884 Suite "First-party client — production handshake exchange" failed after 31.642 seconds with 1 issue.
\U00100884 Test run with 14 tests in 1 suite failed after 31.643 seconds with 1 issue.
** TEST EXECUTE FAILED **
FAILED: swift run in apps/Mootx01-App exited 65; log: /x/moot-test-logs/apps_Mootx01-App.log; its last 40 lines:

Failing tests:
\tFirstPartyPinnedExchangeTests.authenticatedTransportHeadGatePrecedesBody()

** TEST EXECUTE FAILED **
"""


def test_names_from_xcodebuild_prefer_its_failing_list_over_swift_testing_display_names():
    assert cl.failing_test_names(XCODEBUILD) == ["FirstPartyPinnedExchangeTests.authenticatedTransportHeadGatePrecedesBody()"]


def test_names_from_swift_test_rust_xctest_and_pytest():
    text = "\n".join([
        "✘ Test hpkeRejects() failed after 0.012 seconds with 1 issue.",
        "✘ Test run with 9 tests failed after 0.2 seconds with 1 issue.",
        "✘ Suite HpkeTests failed after 0.1 seconds with 1 issue.",
        "test store::tests::opens_at_fixed_instant ... FAILED",
        "test store::tests::passes ... ok",
        "Test Case '-[MootKitTests.StoreTests testOpen]' failed (0.010 seconds).",
        "Test case 'StoreTests.testClose()' failed on 'My Mac - Mootx01 (123)' (0.011 seconds)",
        "FAILED tests/unit/test_x.py::test_y - AssertionError: no",
        "FAILED ZONES: Mootx01-App",
    ])
    assert cl.failing_test_names(text) == [
        "store::tests::opens_at_fixed_instant", "MootKitTests.StoreTests.testOpen", "StoreTests.testClose()",
        "tests/unit/test_x.py::test_y", "hpkeRejects()"]


if __name__ == "__main__":
    test_names_from_xcodebuild_prefer_its_failing_list_over_swift_testing_display_names()
    test_names_from_swift_test_rust_xctest_and_pytest()
    print("all passed")
