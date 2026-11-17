"""Exercise selection through the real shell case-name reader chain."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)

RUNTIME = Path(__file__).resolve().parents[1]
_path = RUNTIME / "picks_a_case.py"
_spec = importlib.util.spec_from_file_location("picks_a_case_under_test", _path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
picks_a_case = _module.picks_a_case


@pytest.mark.parametrize(
    "selector,text",
    [
        ("cases_start", 'source "$R/cases_start.sh"\ncases_start "$0"\ncheck "actual" true\n'),
        ("case_picked", 'check() { case_picked "$1" || return; }\ncheck "actual" true\n'),
        ("commentword", '# commentword\ncheck "actual" true\n'),
        ("bodyword", 'check "actual" "echo bodyword"\n'),
    ],
    ids=["wiring", "definition", "comment", "body"],
)
def test_non_case_text_does_not_pick(selector, text):
    assert picks_a_case(selector, text) is False


def test_word_start_in_case_name_is_picked():
    assert picks_a_case("walls", 'check "lane: walls checked" true\n') is True


def test_mid_word_in_case_name_is_not_picked():
    assert picks_a_case("walls", 'check "lane xwalls checked" true\n') is False


def test_case_matching_is_case_sensitive():
    assert picks_a_case("walls", 'check "lane Walls checked" true\n') is False


def test_unparseable_name_picks_conservatively():
    assert picks_a_case("anything", 'check "unterminated\n') is True


@pytest.mark.parametrize(
    "selector,expected",
    [("walls", 0), ("missing", 1)],
    ids=["picked", "not-picked"],
)
def test_cli_exit_for_readable_runner(tmp_path, selector, expected):
    runner = tmp_path / "runner.sh"
    runner.write_text('check "lane walls" true\n')
    result = subprocess.run([sys.executable, str(_path), selector, str(runner)], capture_output=True, text=True)
    assert result.returncode == expected, result.stderr


def test_cli_exit_when_helper_import_fails(tmp_path):
    for name in ("picks_a_case.py", "check_names.py", "picks.py"):
        shutil.copy(_path.parent / name, tmp_path / name)
    runner = tmp_path / "runner.sh"
    runner.write_text('check "lane walls" true\n')
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, str(tmp_path / "picks_a_case.py"), "walls", str(runner)],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 2, result.stderr
    assert result.stderr.startswith("picks_a_case.py: "), result.stderr


ROW_RUNNER = '''\
push_verdict() { python3 -c "import sys; print(sys.argv[1])" "$1" 2>/dev/null || echo error; }
ROW() {
  local pv gv
  pv=$(push_verdict "$2")
  check "walls table: $2 is $1 (push-up $pv, guard $gv)" "true"
}
ROW allowed AKit
ROW refused tooling
'''


def test_unresolved_print_helper_output_picks_conservatively():
    assert picks_a_case("push-up allowed", ROW_RUNNER) is True


def test_cli_continues_for_unresolved_print_helper_output(tmp_path):
    runner = tmp_path / "runner.sh"
    runner.write_text(ROW_RUNNER)
    result = subprocess.run(
        [sys.executable, str(_path), "push-up allowed", str(runner)], capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_unresolved_global_in_name_picks_conservatively():
    assert picks_a_case("some-root/data", 'check "covered (DATA_DIR=$R/data)" true\n') is True


def test_mixed_command_substitution_picks_unresolved_case_conservatively():
    assert picks_a_case("zzz", 'check "$(list "a" "$x")" true\n') is True
