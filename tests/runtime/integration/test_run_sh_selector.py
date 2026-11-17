"""Exercise shell and pytest selection with isolated, throwaway cases."""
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
source "$1/cases_start.sh"
source "$1/case_picked.sh"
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
        ["bash", str(script), str(RUNTIME)],
        env=child_env(selector, CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["== 3 passed, 0 failed"]
    assert log.read_text().splitlines() == ["rit_a first", "rit_b second", "plain third"]


def test_shell_selector_runs_only_named_cases(shell_case):
    script, log = shell_case
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME)],
        env=child_env("rit_", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "run.sh: CODETEAM_RIT_SELECTOR=rit_: only the cases it names run, with the setup steps",
        "== 2 passed, 0 failed",
    ]
    assert log.read_text().splitlines() == ["rit_a first", "rit_b second"]


def test_shell_selector_with_no_matches_exits_before_cases(shell_case):
    script, log = shell_case
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME)],
        env=child_env("nomatch_", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "run.sh: CODETEAM_RIT_SELECTOR=nomatch_ picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]
    assert not log.exists() or log.read_text() == ""


def test_shell_selector_with_no_matches_runs_no_setup(tmp_path):
    script = tmp_path / "cases.sh"
    marker = tmp_path / "setup-mark"
    script.write_text('''#!/bin/bash
source "$1/cases_start.sh"
source "$1/case_picked.sh"
cases_start "$0"
touch "$SETUP_MARK"
PASS=0; FAIL=0
check() {
    case_picked "$1" || return 0
    if eval "$2"; then PASS=$((PASS+1)); else FAIL=$((FAIL+1)); fi
}
step() {
    if eval "$2"; then case_picked "$1" && PASS=$((PASS+1)); else case_picked "$1" && FAIL=$((FAIL+1)); fi
    return 0
}
step "prepare" 'true'
check "verify" 'true'
echo "== $PASS passed, $FAIL failed"
''')
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME)],
        env=child_env("absent", SETUP_MARK=str(marker)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert not marker.exists()
    assert result.stdout.splitlines() == [
        "run.sh: CODETEAM_RIT_SELECTOR=absent picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]


def test_shell_selector_continues_when_helper_import_fails(shell_case, tmp_path):
    script, log = shell_case
    helpers = tmp_path / "helpers"
    helpers.mkdir()
    for name in ("cases_start.sh", "case_picked.sh", "picks_a_case.py", "check_names.py", "picks.py"):
        shutil.copy(RUNTIME / name, helpers / name)
    result = subprocess.run(
        ["bash", str(script), str(helpers)],
        env=child_env("first", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "picks no case" not in result.stdout
    assert log.read_text().splitlines() == ["rit_a first"]


def test_shell_selector_continues_when_runner_is_unreadable(shell_case, tmp_path):
    script, log = shell_case
    script.write_text(script.read_text().replace('cases_start "$0"', 'cases_start "$2"'))
    result = subprocess.run(
        ["bash", str(script), str(RUNTIME), str(tmp_path / "missing.sh")],
        env=child_env("first", CASE_LOG=str(log)), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "picks no case" not in result.stdout
    assert log.read_text().splitlines() == ["rit_a first"]


@pytest.fixture
def pytest_cases(tmp_path):
    shutil.copy(RUNTIME / "conftest.py", tmp_path / "conftest.py")
    shutil.copy(RUNTIME / "picks.py", tmp_path / "picks.py")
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
