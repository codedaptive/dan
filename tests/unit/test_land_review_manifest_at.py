# codechi:test zut
"""Manifest lookup at a git ref."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.change_layers as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def team():
    return SimpleNamespace(repo=Path("/r"), manifest=Path("/r/teams/t.toml"), m={"layers": {"order": ["disk"]}})


@pytest.mark.parametrize(
    "stdout,code,expected",
    [
        pytest.param('[layers]\norder = ["libs/", "apps"]\n', 0, {"layers": {"order": ["libs/", "apps"]}}, id="parsed"),
        pytest.param("", 1, {}, id="missing"),
    ],
)
def test_manifest_at_ref(ports, team, monkeypatch, stdout, code, expected):
    git = Mock(return_value=SimpleNamespace(stdout=stdout, returncode=code))
    monkeypatch.setattr(ports, "git", git)

    manifest = subject.manifest_at(ports, team, "c1")
    assert manifest == expected
    assert manifest is not team.m
    git.assert_called_once_with(Path("/r"), "show", "c1:teams/t.toml", check=False)


def test_manifest_outside_repo_returns_disk_manifest_without_git(ports, team, monkeypatch):
    team.manifest = Path("/elsewhere/t.toml")
    git = Mock()
    monkeypatch.setattr(ports, "git", git)

    assert subject.manifest_at(ports, team, "c1") is team.m
    git.assert_not_called()


def test_invalid_toml_stops_with_ref_and_path(ports, team, monkeypatch):
    class StopManifest(Exception):
        pass

    git = Mock(return_value=SimpleNamespace(stdout="[layers\n", returncode=0))
    die = Mock(side_effect=StopManifest)
    monkeypatch.setattr(ports, "git", git)
    monkeypatch.setattr(ports, "die", die)

    with pytest.raises(StopManifest):
        subject.manifest_at(ports, team, "c1")
    die.assert_called_once_with(
        "c1:teams/t.toml: not valid TOML: Expected ']' at the end of a table declaration (at line 1, column 8)"
    )
    git.assert_called_once_with(Path("/r"), "show", "c1:teams/t.toml", check=False)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'die', 'git', 'layer_violations')
