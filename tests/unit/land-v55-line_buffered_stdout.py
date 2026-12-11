#!/opt/homebrew/bin/python3 -u
"""line_buffered_stdout line-buffers a stdout that can be reconfigured and leaves one that cannot alone."""
import importlib
import io
import sys
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_line_buffered")


def test_file_stdout_becomes_line_buffered():
    raw = io.BytesIO()
    stdout = io.TextIOWrapper(raw, encoding="utf-8")
    assert stdout.line_buffering is False
    with patch.object(sys, "stdout", stdout):
        cl.line_buffered_stdout()
        assert stdout.line_buffering is True
        print("one line")
        assert raw.getvalue() == b"one line\n"


def test_string_stdout_is_left_alone():
    stdout = io.StringIO("kept")
    stdout.seek(0, io.SEEK_END)
    with patch.object(sys, "stdout", stdout):
        cl.line_buffered_stdout()
        assert sys.stdout is stdout
    assert stdout.getvalue() == "kept"


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(bool(failed))
