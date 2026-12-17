# codechi:test zut
"""The workflow expands the supplied manifest path before reading it."""
import pytest


@pytest.mark.parametrize("value,expected", [
    pytest.param(None, "", id="unset"),
    pytest.param("", "", id="empty"),
    pytest.param("~/m/team.toml", "{home}/m/team.toml", id="tilde"),
    pytest.param("/abs/team.toml", "/abs/team.toml", id="absolute"),
])
def test_codeteam_manifest_path(flow, tmp_path, monkeypatch, value, expected):
    observed = []
    def read(path):
        observed.append(path)
        return {}
    monkeypatch.setattr(flow.files, "read_manifest", read)
    assert flow.history(value or "") == "ccwuji"
    assert observed == ([expected.format(home=tmp_path)] if expected else [])
