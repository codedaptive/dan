import importlib
from pathlib import Path
import os
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def config_module(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share"))
    try:
        yield importlib.import_module("team_jj_config")
    finally:
        for name in ("jj_env", "team_jj_config", "jj_wrapper_main", "codeteam_jj"):
            sys.modules.pop(name, None)


def test_explicit_config_wins_over_manifest(config_module, tmp_path):
    config = tmp_path / "explicit.toml"
    config.touch()
    manifest = tmp_path / "broken.toml"
    manifest.write_text("not valid = [")
    assert config_module.team_jj_config({"JJ_CONFIG": str(config), "CODETEAM_MANIFEST": str(manifest)}) == config


@pytest.mark.parametrize("kind", ["missing", "directory"])
def test_invalid_explicit_config_does_not_fall_through(config_module, tmp_path, kind):
    root = tmp_path / "team"
    (root / "land").mkdir(parents=True)
    (root / "land" / "jj-config.toml").touch()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'worktree_root = "{root}"\n')
    bad = tmp_path / "bad"
    if kind == "directory":
        bad.mkdir()
    with pytest.raises(sys.modules["codeteam_jj"].JjError) as caught:
        config_module.team_jj_config({"JJ_CONFIG": str(bad), "CODETEAM_MANIFEST": str(manifest)})
    assert str(caught.value)


@pytest.mark.parametrize("jj_value", [None, ""])
def test_manifest_explicit_worktree_root(config_module, tmp_path, jj_value):
    root = tmp_path / "team"
    (root / "land").mkdir(parents=True)
    config = root / "land" / "jj-config.toml"
    config.touch()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'worktree_root = "{root}"\n')
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    if jj_value is not None:
        environ["JJ_CONFIG"] = jj_value
    assert config_module.team_jj_config(environ) == config


def test_manifest_expands_tilde_in_worktree_root(config_module, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "custom-team"
    (root / "land").mkdir(parents=True)
    (root / "land" / "jj-config.toml").touch()
    manifest = tmp_path / "team.toml"
    manifest.write_text('worktree_root = "~/custom-team"\n')
    assert config_module.team_jj_config({"CODETEAM_MANIFEST": str(manifest)}) == root / "land" / "jj-config.toml"


def test_manifest_default_root_uses_stem(config_module, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "devlop" / "team-aurora"
    (root / "land").mkdir(parents=True)
    (root / "land" / "jj-config.toml").touch()
    manifest = tmp_path / "aurora.toml"
    manifest.write_text("")
    assert config_module.team_jj_config({"CODETEAM_MANIFEST": str(manifest)}) == root / "land" / "jj-config.toml"


def test_symlinked_manifest_uses_target_stem(config_module, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "devlop" / "team-original"
    (root / "land").mkdir(parents=True)
    (root / "land" / "jj-config.toml").touch()
    manifest = tmp_path / "original.toml"
    manifest.write_text("")
    link = tmp_path / "alias.toml"
    link.symlink_to(manifest)
    assert config_module.team_jj_config({"CODETEAM_MANIFEST": str(link)}) == root / "land" / "jj-config.toml"


@pytest.mark.parametrize("kind", ["missing", "directory"])
def test_missing_team_config_raises(config_module, tmp_path, kind):
    root = tmp_path / "team"
    (root / "land").mkdir(parents=True)
    if kind == "directory":
        (root / "land" / "jj-config.toml").mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'worktree_root = "{root}"\n')
    with pytest.raises(sys.modules["codeteam_jj"].JjError) as caught:
        config_module.team_jj_config({"CODETEAM_MANIFEST": str(manifest)})
    assert str(caught.value)


@pytest.mark.parametrize("kind", ["missing", "directory", "invalid"])
def test_unreadable_or_invalid_manifest_raises(config_module, tmp_path, kind):
    manifest = tmp_path / "manifest.toml"
    if kind == "directory":
        manifest.mkdir()
    elif kind == "invalid":
        manifest.write_text("[invalid\n")
    with pytest.raises(sys.modules["codeteam_jj"].JjError) as caught:
        config_module.team_jj_config({"CODETEAM_MANIFEST": str(manifest)})
    assert str(caught.value)


def test_no_route_never_falls_back_to_user_config(config_module, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    user_config = tmp_path / ".config" / "jj" / "config.toml"
    user_config.parent.mkdir(parents=True)
    user_config.touch()
    with pytest.raises(sys.modules["codeteam_jj"].JjError) as caught:
        config_module.team_jj_config({})
    assert str(caught.value)
