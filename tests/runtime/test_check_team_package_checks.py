import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "bin/codeteam-check-team"


@pytest.fixture
def checker():
    loader = importlib.machinery.SourceFileLoader("check_team_packages_under_test", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    with patch("subprocess.run", side_effect=AssertionError("subprocess during import")):
        loader.exec_module(module)
    return module


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    (tmp_path / "crates/cli").mkdir(parents=True)
    (tmp_path / "crates/cli/Cargo.toml").write_text("fixture\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    return tmp_path


def test_unowned_package_is_a_failing_row(checker, repo):
    rows = checker.package_checks(repo, [{"path": "docs"}])
    assert len(rows) == 1
    ok, message, hint = rows[0]
    assert ok is False
    assert message == "crates/cli has no lane; its code would fall to the orc zone"
    assert isinstance(hint, str)


def test_each_unowned_package_has_a_failing_row(checker, repo):
    (repo / "tools/x").mkdir(parents=True)
    (repo / "tools/x/Package.swift").write_text("fixture\n")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "second package"], check=True)
    rows = checker.package_checks(repo, [{"path": "docs"}])
    assert [(ok, message) for ok, message, hint in rows] == [
        (False, "crates/cli has no lane; its code would fall to the orc zone"),
        (False, "tools/x has no lane; its code would fall to the orc zone"),
    ]
    assert all(isinstance(hint, str) for _, _, hint in rows)


def test_all_packages_owned_is_one_success_row(checker, repo):
    assert checker.package_checks(repo, [{"path": "crates/cli"}]) == [
        (True, "every code package sits in a lane (R-41)", "")
    ]


def test_git_failure_is_one_failing_row(checker, tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    rows = checker.package_checks(tmp_path, [])
    assert len(rows) == 1
    assert len(rows[0]) == 3
    assert rows[0][0] is False
    assert isinstance(rows[0][1], str)
    assert isinstance(rows[0][2], str)
