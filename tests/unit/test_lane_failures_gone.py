import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from lane_failures_gone import lane_failures_gone


@pytest.mark.parametrize("line", [
    "FAIL pk/A/test_a.py pk/A/test_b.sh (exit 1)",
    "FAILED pk/A/test_a.py::test_one - assertion",
    "ERROR pk/A/test_a.py::test_one - collection error",
])
def test_missing_named_failure_files_are_gone(tmp_path, line):
    assert lane_failures_gone([line], [], tmp_path) is True


def test_absolute_failure_path_is_relative_to_root(tmp_path):
    assert lane_failures_gone([f"FAILED {tmp_path}/pk/A/test_a.py::test_one"], [], tmp_path) is True


def test_any_existing_named_file_prevents_gone(tmp_path):
    existing = tmp_path / "pk/A/test_b.sh"
    existing.parent.mkdir(parents=True)
    existing.write_text("test")
    assert lane_failures_gone(["FAIL pk/A/test_a.py pk/A/test_b.sh (exit 1)"], [], tmp_path) is False


def test_existing_absolute_pytest_file_prevents_gone(tmp_path):
    existing = tmp_path / "test_a.py"
    existing.write_text("test")
    assert lane_failures_gone([f"ERROR {existing}::test_one"], [], tmp_path) is False


@pytest.mark.parametrize("lines", [
    ["boom"], ["FAIL command (exit 1)"], ["some output pk/A/test_a.py"], [],
])
def test_no_named_failure_file_is_not_gone(tmp_path, lines):
    assert lane_failures_gone(lines, [], tmp_path) is False


def test_pytest_only_first_word_is_a_failure_file(tmp_path):
    (tmp_path / "existing.py").write_text("test")
    assert lane_failures_gone(["FAILED test_a.txt existing.py"], [], tmp_path) is True


def test_exit_text_is_not_a_failure_file(tmp_path):
    assert lane_failures_gone(["FAIL command (exit 1 missing.py)"], [], tmp_path) is False


def test_deleted_recorded_ts_file_is_gone(tmp_path):
    assert lane_failures_gone([], ["src/a.test.ts"], tmp_path) is True


def test_existing_recorded_ts_file_is_not_gone(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.test.ts").write_text("test")
    assert lane_failures_gone([], ["src/a.test.ts"], tmp_path) is False


def test_existing_recorded_file_prevents_deleted_tail_from_unlocking(tmp_path):
    (tmp_path / "existing.ts").write_text("test")
    assert lane_failures_gone(["FAIL deleted.py (exit 1)"], ["existing.ts"], tmp_path) is False


def test_coloured_fail_names_deleted_file(tmp_path):
    assert lane_failures_gone(["\x1b[31mFAIL\x1b[0m pk/a.py (exit 1)"], [], tmp_path) is True


def test_fail_line_names_deleted_ts_file(tmp_path):
    assert lane_failures_gone(["FAIL src/a.test.ts (exit 1)"], [], tmp_path) is True


def test_batch_label_does_not_name_a_file(tmp_path):
    assert lane_failures_gone(["FAIL 2 pytest files (exit 1)"], [], tmp_path) is False


def test_existing_absolute_file_in_fail_line_prevents_gone(tmp_path):
    existing = tmp_path / "test_a.py"
    existing.write_text("test")
    assert lane_failures_gone([f"FAIL {existing} (exit 1)"], [], tmp_path) is False
