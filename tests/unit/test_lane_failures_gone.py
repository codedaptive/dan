import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from lane_failures_gone import lane_failures_gone


@pytest.mark.parametrize("lines, recorded, existing, expected", [
    (["FAIL pk/A/test_a.py pk/A/test_b.sh (exit 1)"], [], [], True),
    (["FAILED pk/A/test_a.py::test_one - assertion"], [], [], True),
    (["ERROR pk/A/test_a.py::test_one - collection error"], [], [], True),
    (["FAILED {root}/pk/A/test_a.py::test_one"], [], [], True),
    (["FAIL pk/A/test_a.py pk/A/test_b.sh (exit 1)"], [], ["pk/A/test_b.sh"], False),
    (["ERROR {root}/test_a.py::test_one"], [], ["test_a.py"], False),
    (["boom"], [], [], False),
    (["FAIL command (exit 1)"], [], [], False),
    (["some output pk/A/test_a.py"], [], [], False),
    ([], [], [], False),
    (["FAILED test_a.txt existing.py"], [], ["existing.py"], True),
    (["FAIL command (exit 1 missing.py)"], [], [], False),
    ([], ["src/a.test.ts"], [], True),
    ([], ["src/a.test.ts"], ["src/a.test.ts"], False),
    (["FAIL deleted.py (exit 1)"], ["existing.ts"], ["existing.ts"], False),
    (["\x1b[31mFAIL\x1b[0m pk/a.py (exit 1)"], [], [], True),
    (["FAIL src/a.test.ts (exit 1)"], [], [], True),
    (["FAIL 2 pytest files (exit 1)"], [], [], False),
    (["FAIL {root}/test_a.py (exit 1)"], [], ["test_a.py"], False),
], ids=["missing-fail", "missing-failed", "missing-error", "missing-absolute",
        "existing-named", "existing-absolute-error", "no-name", "command", "output-path",
        "empty", "first-pytest-word", "exit-text", "missing-recorded", "existing-recorded",
        "recorded-prevents-unlock", "coloured", "missing-ts", "batch-label", "existing-absolute-fail"])
def test_lane_failures_gone(tmp_path, lines, recorded, existing, expected):
    for name in existing:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test")
    assert lane_failures_gone([line.format(root=tmp_path) for line in lines], recorded, tmp_path) is expected
