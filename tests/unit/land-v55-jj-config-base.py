"""jj_config passes the manifest's base bookmark to write_config, which makes it an immutable head."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def configure(monkeypatch, tmp_path):
    loader = importlib.machinery.SourceFileLoader("cl_v55_jj_config_base", str(ROOT / "bin" / "codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    cl = importlib.util.module_from_spec(spec)
    with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
        loader.exec_module(cl)

    calls = []

    def write_config(*args, **kwargs):
        calls.append((args, kwargs))

    def git(repo, *args, **kwargs):
        return SimpleNamespace(stdout={"user.name": "Test User\n", "user.email": "test@example.com\n"}[args[-1]])

    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(write_config=write_config))
    monkeypatch.setattr(cl, "git", git)

    def run(manifest):
        team = SimpleNamespace(dir=tmp_path, repo=tmp_path / "repo", m=manifest, integration="other-integration",
                               c=lambda key, default=None: manifest.get("land", {}).get(key, default))
        result = cl.jj_config(team)
        assert len(calls) == 1
        return result, calls[0]

    return run


def test_manifest_base_is_passed_as_keyword(configure):
    _, (args, kwargs) = configure({"base": "develop/1.1.x"})
    assert kwargs.get("base_bookmark") == "develop/1.1.x"
    assert "base_bookmark" in kwargs
    assert len(args) == 1


def test_missing_base_defaults_to_main(configure):
    _, (_, kwargs) = configure({})
    assert kwargs.get("base_bookmark") == "main"


def test_lab_uses_manifest_base_not_integration(configure):
    _, (_, kwargs) = configure({"mode": "lab", "base": "trunk-x", "land": {"integration": "lab-int"}})
    assert kwargs.get("base_bookmark") == "trunk-x"


def test_identity_auto_track_and_returned_path_are_unchanged(configure, tmp_path):
    result, (args, kwargs) = configure({"land": {"jj_auto_track": ["zone/*", "wo/*"]}})
    assert result == tmp_path / "jj-config.toml"
    assert args == (tmp_path / "jj-config.toml",)
    assert kwargs["user_name"] == "Test User"
    assert kwargs["user_email"] == "test@example.com"
    assert kwargs["auto_track"] == ("zone/*", "wo/*")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
