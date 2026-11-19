"""Classify pytest summary lines that ran no tests because all were skipped."""
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "codeteam_pytest_only_skipped", ROOT / "share" / "codeteam_pytest_only_skipped.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode


@pytest.mark.parametrize("line, expected", [
    ("89 skipped in 1.20s", True),
    ("===== 3 skipped, 2 deselected, 1 warning in 0.10s =====", True),
    ("1 skipped, 2 warnings in 0.01s", True),
    ("2 passed, 1 skipped in 0.10s", False),
    ("1 xfailed, 1 skipped in 0.10s", False),
    ("1 xpassed, 1 skipped in 0.1s", False),
    ("1 failed, 1 skipped in 0.1s", False),
    ("1 error, 1 skipped in 0.1s", False),
    ("3 deselected in 0.01s", False),
    ("no tests ran in 0.01s", False),
    ("test result: ok. 0 passed; 0 failed", False),
    ("", False),
], ids=["skipped", "padded-deselected-warning", "warnings", "passed", "xfailed", "xpassed",
        "failed", "error", "deselected", "no-tests", "cargo", "empty"])
def test_pytest_only_skipped(line, expected):
    assert module.pytest_only_skipped(line) is expected
