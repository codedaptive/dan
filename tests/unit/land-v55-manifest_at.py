"""Manifest lookup at a git ref."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_manifest_at", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, {"SSH_AUTH_SOCK": "/tmp/agent.sock"}), patch.object(
    subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)
):
    loader.exec_module(cl)


@pytest.fixture
def team():
    return SimpleNamespace(repo=Path("/r"), manifest=Path("/r/teams/t.toml"),
                           m={"layers": {"order": ["disk"]}})


def test_manifest_in_repo_is_parsed_at_ref(team, monkeypatch):
    git = Mock(return_value=SimpleNamespace(stdout='[layers]\norder = ["libs/", "apps"]\n', returncode=0))
    monkeypatch.setattr(cl, "git", git)

    assert cl.manifest_at(team, "c1") == {"layers": {"order": ["libs/", "apps"]}}
    git.assert_called_once_with(Path("/r"), "show", "c1:teams/t.toml", check=False)


def test_manifest_outside_repo_returns_disk_manifest_without_git(team, monkeypatch):
    team.manifest = Path("/elsewhere/t.toml")
    git = Mock()
    monkeypatch.setattr(cl, "git", git)

    assert cl.manifest_at(team, "c1") is team.m
    git.assert_not_called()


def test_missing_manifest_at_ref_returns_no_manifest(team, monkeypatch):
    git = Mock(return_value=SimpleNamespace(stdout="", returncode=1))
    monkeypatch.setattr(cl, "git", git)

    manifest = cl.manifest_at(team, "c1")
    assert manifest == {}
    assert manifest is not team.m
    git.assert_called_once_with(Path("/r"), "show", "c1:teams/t.toml", check=False)


def test_invalid_toml_stops_with_ref_and_path(team, monkeypatch):
    class StopManifest(Exception):
        pass

    git = Mock(return_value=SimpleNamespace(stdout="[layers\n", returncode=0))
    die = Mock(side_effect=StopManifest)
    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl, "die", die)

    with pytest.raises(StopManifest):
        cl.manifest_at(team, "c1")
    die.assert_called_once_with(
        "c1:teams/t.toml: not valid TOML: "
        "Expected ']' at the end of a table declaration (at line 1, column 8)"
    )
    git.assert_called_once_with(Path("/r"), "show", "c1:teams/t.toml", check=False)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
