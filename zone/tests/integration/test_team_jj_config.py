import importlib
import os
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def config_module(monkeypatch, tmp_path):
    # HOME holds a user jj config in every case, so a route that fell back to ~/.config/jj would show.
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".config" / "jj").mkdir(parents=True)
    (tmp_path / ".config" / "jj" / "config.toml").touch()
    # Put sys.modules back as it was: a later test file that imported codeteam_jj at collection holds that load's
    # JjError, and a fresh load left behind would raise another class.
    saved = {name: sys.modules.get(name) for name in ("team_jj_config", "codeteam_jj")}
    try:
        yield importlib.import_module("team_jj_config")
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


# Values in environ are paths under tmp_path ("{tmp}"), or "" as given; link: a symlink to the manifest, named in
# environ instead of it.
@pytest.mark.parametrize("environ, manifest_name, contents, link, expected", [
    pytest.param({"JJ_CONFIG": "{tmp}/explicit.toml", "CODETEAM_MANIFEST": "{tmp}/broken.toml"}, "broken.toml",
                 "not valid = [", None, "explicit.toml", id="explicit-wins-over-manifest"),
    pytest.param({"CODETEAM_MANIFEST": "{tmp}/team.toml"}, "team.toml", 'worktree_root = "{tmp}/team"\n', None,
                 "team/land/jj-config.toml", id="worktree-root"),
    pytest.param({"CODETEAM_MANIFEST": "{tmp}/team.toml", "JJ_CONFIG": ""}, "team.toml",
                 'worktree_root = "{tmp}/team"\n', None, "team/land/jj-config.toml", id="worktree-root-empty-jj-config"),
    pytest.param({"CODETEAM_MANIFEST": "{tmp}/team.toml"}, "team.toml", 'worktree_root = "~/custom-team"\n', None,
                 "custom-team/land/jj-config.toml", id="tilde"),
    pytest.param({"JJ_CONFIG": "~/explicit.toml"}, "team.toml", "", None, "explicit.toml", id="home-jj-config"),
    pytest.param({"CODETEAM_MANIFEST": "~/team.toml"}, "team.toml", 'worktree_root = "{tmp}/team"\n', None,
                 "team/land/jj-config.toml", id="home-manifest"),
    pytest.param({"CODETEAM_MANIFEST": "{tmp}/aurora.toml"}, "aurora.toml", "", None,
                 "devlop/team-aurora/land/jj-config.toml", id="default-stem"),
    pytest.param({"CODETEAM_MANIFEST": "{tmp}/alias.toml"}, "original.toml", "", "alias.toml",
                 "devlop/team-original/land/jj-config.toml", id="symlink-target-stem"),
])
def test_team_jj_config_found(config_module, tmp_path, environ, manifest_name, contents, link, expected):
    config = tmp_path / expected
    config.parent.mkdir(parents=True, exist_ok=True)
    config.touch()
    (tmp_path / manifest_name).write_text(contents.format(tmp=tmp_path))
    if link:
        (tmp_path / link).symlink_to(tmp_path / manifest_name)
    assert config_module.team_jj_config({key: value.format(tmp=tmp_path) for key, value in environ.items()}) == config


# A missing or unreadable manifest is refused and names CODETEAM_MANIFEST.
@pytest.mark.parametrize("environ, make_dir, manifest", [
    pytest.param({"CODETEAM_MANIFEST": "none.toml"}, None, None, id="manifest-missing"),
    pytest.param({"CODETEAM_MANIFEST": "none.toml"}, "none.toml", None, id="manifest-directory"),
    pytest.param({"CODETEAM_MANIFEST": "team.toml"}, None, "[invalid\n", id="manifest-invalid"),
])
def test_team_jj_config_refused(config_module, tmp_path, environ, make_dir, manifest):
    (tmp_path / "team" / "land").mkdir(parents=True)
    (tmp_path / "team" / "land" / "jj-config.toml").touch()
    (tmp_path / "team.toml").write_text(manifest or f'worktree_root = "{tmp_path / "team"}"\n')
    if make_dir:
        (tmp_path / make_dir).mkdir()
    with pytest.raises(sys.modules["codeteam_jj"].JjError) as caught:
        config_module.team_jj_config({key: str(tmp_path / value) for key, value in environ.items()})
    assert "CODETEAM_MANIFEST" in str(caught.value)


# The team config exists unless team_config is False; make_dir names a directory to create instead of a file.
@pytest.mark.parametrize("environ, team_config, make_dir", [
    pytest.param({"JJ_CONFIG": "bad", "CODETEAM_MANIFEST": "team.toml"}, True, None, id="explicit-missing"),
    pytest.param({"JJ_CONFIG": "bad", "CODETEAM_MANIFEST": "team.toml"}, True, "bad", id="explicit-directory"),
    pytest.param({"CODETEAM_MANIFEST": "team.toml"}, False, None, id="team-config-missing"),
    pytest.param({"CODETEAM_MANIFEST": "team.toml"}, False, "team/land/jj-config.toml", id="team-config-directory"),
    pytest.param({}, True, None, id="no-route-no-user-config-fallback"),
])
def test_team_jj_config_none(config_module, tmp_path, environ, team_config, make_dir):
    (tmp_path / "team" / "land").mkdir(parents=True)
    if team_config:
        (tmp_path / "team" / "land" / "jj-config.toml").touch()
    (tmp_path / "team.toml").write_text(f'worktree_root = "{tmp_path / "team"}"\n')
    if make_dir:
        (tmp_path / make_dir).mkdir()
    assert config_module.team_jj_config({key: str(tmp_path / value) for key, value in environ.items()}) is None
