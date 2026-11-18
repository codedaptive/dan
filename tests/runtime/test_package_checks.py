import importlib.util
from pathlib import Path
import subprocess
from unittest.mock import Mock

import pytest


MODULE = Path(__file__).resolve().parents[2] / "bin/land_v55/session/package_checks.py"


@pytest.fixture
def checker(monkeypatch):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    spec = importlib.util.spec_from_file_location("package_checks_under_test", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rule = Mock()
    monkeypatch.setattr(module, "_rule", lambda: rule)
    return module.package_checks, rule


def test_unowned_lines_become_failing_rows_in_order(checker, tmp_path):
    package_checks, rule = checker
    rule.return_value = ["first package is unowned", "second package is unowned"]
    lanes = [{"path": "docs"}]

    rows = package_checks(tmp_path, lanes)

    rule.assert_called_once_with(tmp_path, "HEAD", lanes)
    assert [(ok, message) for ok, message, hint in rows] == [
        (False, "first package is unowned"),
        (False, "second package is unowned"),
    ]
    assert all(isinstance(hint, str) for _, _, hint in rows)


def test_no_unowned_packages_is_one_success_row(checker, tmp_path):
    package_checks, rule = checker
    rule.return_value = []
    lanes = [{"path": "."}]

    assert package_checks(tmp_path, lanes) == [
        (True, "every code package sits in a lane (R-41)", "")
    ]
    rule.assert_called_once_with(tmp_path, "HEAD", lanes)


def test_called_process_error_is_one_failing_row(checker, tmp_path):
    package_checks, rule = checker
    rule.side_effect = subprocess.CalledProcessError(1, "git")
    lanes = [{"path": "docs"}]

    rows = package_checks(tmp_path, lanes)

    rule.assert_called_once_with(tmp_path, "HEAD", lanes)
    assert len(rows) == 1
    ok, message, hint = rows[0]
    assert ok is False
    assert isinstance(message, str)
    assert isinstance(hint, str)


def test_os_error_is_one_failing_row(checker, tmp_path):
    package_checks, rule = checker
    rule.side_effect = OSError("git unavailable")
    lanes = [{"path": "docs"}]

    rows = package_checks(tmp_path, lanes)

    rule.assert_called_once_with(tmp_path, "HEAD", lanes)
    assert len(rows) == 1
    ok, message, hint = rows[0]
    assert ok is False
    assert isinstance(message, str)
    assert isinstance(hint, str)
