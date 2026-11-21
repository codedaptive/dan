#!/opt/homebrew/bin/python3 -u
"""Pure stopped_by contracts: how a step's outcome and output read as a full disk, a compile cache error or a test
failure. The changelog notice, Stage 2 step record, checked_members, team_env and feature-save locking tests are in
tests/integration/land-v52-tidy-io.py, because they build a real team on disk (rule 11)."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# Point the build queue at a scratch folder, so nothing these tests run reaches the checkout or the live queue.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_tidy", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(cl)


def test_stopped_by():
    disk = ("OSError: [Errno 28] No space left on device: '/team-moot/land/tmp/x'",
            "error: failed to write `target/debug/deps/x.rmeta`: No space left on device (os error 28)",
            "fatal: write error: No space left on device", "sh: line 1: echo: write error: ENOSPC")
    cache = "<unknown>:0: error: cannot create CAS filesystem: not a IncludeFileList node kind [#CompilationCaching]"
    untagged = ("error: CAS error: unsupported compile result schema found",
                "error: failed to update cache: cache poisoned for 'e37ee2e9c191648a' (new='llvmcas://05026ffa' vs. "
                "existing 'llvmcas://85fa99d3')")
    poisoned = ("error: failed to update cache: cache poisoned for '4a19' (new='llvmcas://747a' vs. "
                "existing 'llvmcas://553a')\n")
    ran = ("\U00100884 Test run with 1409 tests in 179 suites failed after 24.575 seconds with 2 issues.",
           "\t Executed 12 tests, with 1 failure (0 unexpected) in 0.512 (0.600) seconds",
           "test result: FAILED. 3 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out",
           "==== 1 failed, 30 passed in 1.23s ====")
    not_ran = ("", "\t Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.021) seconds", "** TEST FAILED **")
    cases = [(status, text, "disk") for text in disk for status in ("FAIL", "HUNG")]
    cases += [("PASS", "test_enospc_is_reported ... No space left on device ... ok", None),
              ("FAIL", "assertion failed: left == right (3 != 4)", None),
              ("FAIL", cache, "cache"), ("HUNG", cache, "cache"), ("PASS", cache, None),
              ("FAIL", cache + "\nerror: No space left on device", "disk"),
              ("FAIL", "note: see [#CompilationCaching] for how the cache works", None)]
    cases += [(status, text, expected) for text in untagged for status, expected in (("FAIL", "cache"), ("PASS", None))]
    cases += [("FAIL", "XCTAssertEqual failed: the cache poisoned flag was not set", None)]
    cases += [("FAIL", poisoned + text + "\n** TEST FAILED **", None) for text in ran]
    cases += [("FAIL", poisoned + text, "cache") for text in not_ran]
    cases += [("FAIL", "No space left on device\nTest run with 3 tests in 1 suite failed after 1 seconds", "disk")]
    failed = []
    for number, (status, text, expected) in enumerate(cases, 1):
        try:
            assert cl.stopped_by(status, text) == expected
        except Exception as exc:
            failed.append(number)
            print(f"  FAIL row {number}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS row {number}")
    assert not failed, f"failed rows: {failed}"


if __name__ == "__main__":
    failed = 0
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            test()
            print(f"  PASS {test.__name__}")
        except (Exception, SystemExit) as exc:
            failed += 1
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
