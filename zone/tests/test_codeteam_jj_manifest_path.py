"""codeteam_jj.codeteam_manifest_path: CODETEAM_MANIFEST read with ~ expanded, through the loaded layer."""

import pytest

from test_codeteam_jj import load_jj


@pytest.mark.parametrize("value,expected", [
    pytest.param(None, "", id="unset"),
    pytest.param("", "", id="empty"),
    pytest.param("~/m/team.toml", "{home}/m/team.toml", id="tilde"),
    pytest.param("/abs/team.toml", "/abs/team.toml", id="absolute"),
])
def test_codeteam_manifest_path(tmp_path, monkeypatch, value, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    environ = {} if value is None else {"CODETEAM_MANIFEST": value}
    assert load_jj("manifest_path_test").codeteam_manifest_path(environ) == expected.format(home=tmp_path)
