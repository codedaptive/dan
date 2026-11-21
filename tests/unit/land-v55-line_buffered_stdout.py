#!/opt/homebrew/bin/python3 -u
"""line_buffered_stdout line-buffers a stdout that can be reconfigured and leaves one that cannot alone."""
import importlib.machinery
import importlib.util
import io
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_line_buffered", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_file_stdout_becomes_line_buffered():
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    assert stdout.line_buffering is False
    with patch.object(sys, "stdout", stdout):
        cl.line_buffered_stdout()
    assert stdout.line_buffering is True


def test_line_reaches_file_as_printed():
    raw = io.BytesIO()
    stdout = io.TextIOWrapper(raw, encoding="utf-8")
    with patch.object(sys, "stdout", stdout):
        cl.line_buffered_stdout()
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
