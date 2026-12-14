"""Whether a Python script in a test folder runs under pytest rather than as `python3 <file>`.

The rule is the one orc's jin.toml applies, line by line, so test-one runs a script the way the zone's jin loops do:
the file has a test function (a line starting `def test_`, `async def test_` or four spaces then `def test_`) and is
not a program of its own (no line holds `__main__`, none starts with `sys.exit` or `raise SystemExit`). A file that
cannot be read is not run under pytest.
"""
import re

_PROGRAM = re.compile(r"__main__|^(sys\.exit|raise SystemExit)", re.MULTILINE)
_TEST_FUNCTION = re.compile(r"^(async )?def test_|^    def test_", re.MULTILINE)


def _runs_under_pytest(path, *, ports):
    try:
        text = ports.files.read_text(path, errors="replace")
    except OSError:
        return False
    return not _PROGRAM.search(text) and bool(_TEST_FUNCTION.search(text))
