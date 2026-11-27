"""History-mr contracts for land's repository and command layer."""
import importlib
import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_mr_layer", run=None)


@pytest.mark.parametrize("already_setup", [False, True], ids=["first-setup", "switched-jj-team"])
def test_ensure_jj_repo_mr(tmp_path, monkeypatch, already_setup):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    land = tmp_path / "land"
    land.mkdir()
    if already_setup:
        (repo / ".jj").mkdir()
        (land / "jj-setup.json").write_text('{}')
    team = SimpleNamespace(repo=repo, dir=land, integration="integration-team",
                           zones={"app": ["app"], "lib": ["lib"]}, m={"base": "trunk"},
                           c=lambda key, default: default)
    setup_repo = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="mr"))
    monkeypatch.setattr(cl.codeteam_jj, "setup_repo", setup_repo)
    cfg = tmp_path / "config.toml"

    cl.ensure_jj_repo(team, cfg)
    cl.ensure_jj_repo(team, cfg)

    if already_setup:
        assert (land / "jj-setup.json").read_text() == '{}'
    expected = [call(repo, config=cfg, base="trunk", integration="integration-team",
                     zones={"app": ["app"], "lib": ["lib"], "orc": ["."]})]
    assert setup_repo.call_args_list == expected


@pytest.mark.parametrize("previous, exits", [(None, False), ("other.toml", False), (None, True), ("other.toml", True)],
                         ids=["unset-return", "set-return", "unset-exit", "set-exit"])
def test_main_manifest_environment(tmp_path, monkeypatch, previous, exits):
    monkeypatch.chdir(tmp_path)
    if previous is None:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_MANIFEST", previous)
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\nv55 = true\n')
    observed = []

    def write_config(*args, **kwargs):
        observed.append(os.environ.get("CODETEAM_MANIFEST"))
        if exits:
            raise SystemExit(7)

    monkeypatch.setattr(cl.codeteam_jj, "write_config", write_config)
    try:
        cl.main(["team.toml", "jj-config"])
    except SystemExit as exc:
        assert exits and exc.code == 7

    assert (observed, os.environ.get("CODETEAM_MANIFEST")) == ([str(manifest)], previous)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
