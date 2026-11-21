import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_vitest_failures import vitest_failures

RAW = "\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/mcp-daemon.test.ts\x1b[2m > \x1b[22mmcp daemon\x1b[2m > \x1b[22mstarts one server"
LABELED = " FAIL   engine  __tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"
UNLABELED = " FAIL  src/a.test.ts > group > case one"


@pytest.mark.parametrize("text, expected", [
    pytest.param(RAW, [("__tests__/mcp-daemon.test.ts", "__tests__/mcp-daemon.test.ts > mcp daemon > starts one server")], id="colour-project"),
    pytest.param(LABELED, [("__tests__/daemon-older-version.test.ts", "__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install")], id="project"),
    pytest.param(UNLABELED, [("src/a.test.ts", "src/a.test.ts > group > case one")], id="no-project"),
    *[pytest.param(f"{code} FAIL \x1b[0m {code}src/a.test.ts\x1b[0m > group > case one", [("src/a.test.ts", "src/a.test.ts > group > case one")], id=ident)
      for ident, code in [("colon", "\x1b[38:5:196m"), ("less", "\x1b[<1m"), ("equals", "\x1b[=3h"), ("greater", "\x1b[>4;2m")]],
    *[pytest.param(line, [("src/broken.test.ts", None)], id=ident) for ident, line in [
        ("file-bracket", " FAIL  src/broken.test.ts [ src/broken.test.ts ]"),
        ("project-file-bracket", " FAIL   engine  src/broken.test.ts [ src/broken.test.ts ]"),
        ("file", " FAIL  src/broken.test.ts"), ("project-file", " FAIL   engine  src/broken.test.ts")]],
    pytest.param("\n".join([UNLABELED, LABELED, UNLABELED, " FAIL  src/a.test.ts > group > case two", LABELED]),
                 [("src/a.test.ts", "src/a.test.ts > group > case one"),
                  ("__tests__/daemon-older-version.test.ts", "__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"),
                  ("src/a.test.ts", "src/a.test.ts > group > case two")], id="deduplicated-order"),
    *[pytest.param(line, [], id=ident) for ident, line in [
        ("summary", " ❯  engine  __tests__/mcp-daemon.test.ts (17 tests | 8 failed) 30007ms"),
        ("pass-with-failed-text", "     \x1b[33m\x1b[2m✓\x1b[22m\x1b[39m returns FAILED when indexAll throws SQLITE_CONSTRAINT \x1b[33m 3537\x1b[2mms\x1b[22m\x1b[39m"),
        ("pass", "   ✓ src/ok.test.ts (3 tests) 12ms"), ("unittest", "FAIL: test_x (mod.Case)"),
        ("zone", "FAIL tests zone (12 s)"), ("error", "error: 2 tests FAILED in this run"),
        ("cargo", "test a::b ... FAILED"), ("pytest", "FAILED tests/x.py::test_y"), ("empty", "")]],
])
def test_vitest_failures(text, expected):
    assert vitest_failures(text) == expected
