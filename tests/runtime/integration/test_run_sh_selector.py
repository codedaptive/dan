"""Exercise shell and pytest selection with isolated, throwaway cases."""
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
ROOT = RUNTIME.parents[1]


def child_env(selector, **extra):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "TMPDIR": os.environ.get("TMPDIR", "/tmp"),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        **extra,
    }
    if selector is not None:
        env["CODETEAM_RIT_SELECTOR"] = selector
    return env


@pytest.fixture
def shell_case(tmp_path):
    script = tmp_path / "cases.sh"
    script.write_text('''#!/bin/bash
source "$1"
cases_start "$0"
PASS=0; FAIL=0
check() {
    case_picked "$1" || return 0
    if eval "$2"; then PASS=$((PASS+1)); else FAIL=$((FAIL+1)); fi
}
mark() { echo "$1" >> "$2"; }
check "rit_a first" 'mark "rit_a first" "$CASE_LOG"'
check "rit_b second" 'mark "rit_b second" "$CASE_LOG"'
check "plain third" 'mark "plain third" "$CASE_LOG"'
echo "== $PASS passed, $FAIL failed"
''')
    return script, tmp_path / "case.log"


@pytest.mark.parametrize("selector", [None, ""])
def test_shell_without_selector_runs_all_cases(shell_case, selector):
    script, log = shell_case
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME / "case_select.sh")],
        env=child_env(selector, CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["== 3 passed, 0 failed"]
    assert log.read_text().splitlines() == ["rit_a first", "rit_b second", "plain third"]


def test_shell_selector_runs_only_named_cases(shell_case):
    script, log = shell_case
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME / "case_select.sh")],
        env=child_env("rit_", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "run.sh: CODETEAM_RIT_SELECTOR=rit_: only the cases it names run",
        "== 2 passed, 0 failed",
    ]
    assert log.read_text().splitlines() == ["rit_a first", "rit_b second"]


def test_shell_selector_with_no_matches_exits_before_cases(shell_case):
    script, log = shell_case
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME / "case_select.sh")],
        env=child_env("nomatch_", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "run.sh: CODETEAM_RIT_SELECTOR=nomatch_ picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]
    assert not log.exists() or log.read_text() == ""


@pytest.mark.parametrize("name,expected", [("walls: rit_x", 0), ("test_rit_x", 1)], ids=["picked", "not-picked"])
def test_selector_cli_reads_stdin(name, expected):
    result = subprocess.run(
        [sys.executable, str(RUNTIME / "name_picks.py"), "rit_"],
        input=name, env=child_env(None), capture_output=True, text=True,
    )
    assert result.returncode == expected, result.stderr


@pytest.fixture
def pytest_cases(tmp_path):
    shutil.copy(RUNTIME / "conftest.py", tmp_path / "conftest.py")
    shutil.copy(RUNTIME / "name_picks.py", tmp_path / "name_picks.py")
    (tmp_path / "test_cases.py").write_text('''import os
from pathlib import Path
import pytest

def record(name):
    with Path(os.environ["CASE_LOG"]).open("a") as f:
        f.write(name + "\\n")

def test_rit_a():
    record("a")

def test_other():
    record("other")

@pytest.mark.parametrize("value", [pytest.param("picked", id="rit_x"), pytest.param("other", id="plain")])
def test_param(value):
    record(value)
''')
    return tmp_path, tmp_path / "case.log"


@pytest.mark.parametrize("selector", [None, ""])
def test_pytest_without_selector_keeps_all_items(pytest_cases, selector):
    folder, log = pytest_cases
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(folder)],
        env=child_env(selector, CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "4 passed" in result.stdout
    assert log.read_text().splitlines() == ["a", "other", "picked", "other"]


def test_pytest_selector_keeps_names_and_nodeids(pytest_cases):
    folder, log = pytest_cases
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(folder)],
        env=child_env("rit_", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed, 2 deselected" in result.stdout
    assert any("rit_" in line and "2" in line for line in result.stdout.splitlines())
    assert log.read_text().splitlines() == ["a", "picked"]


def test_pytest_selector_with_no_matches_exits_five(pytest_cases):
    folder, log = pytest_cases
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(folder)],
        env=child_env("zzz_", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 5, result.stdout + result.stderr
    assert "4 deselected" in result.stdout
    assert any("zzz_" in line and "4" in line and "0" in line for line in result.stdout.splitlines())
    assert not log.exists()


def test_current_shell_suite_has_no_selected_case():
    spec = importlib.util.spec_from_file_location("name_picks_real", RUNTIME / "name_picks.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.picks("rit_", (ROOT / "tests" / "run.sh").read_text()) is False
