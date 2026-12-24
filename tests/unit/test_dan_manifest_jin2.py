# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.manifest.landing import jin2
from dan.manifest.reader import runs_ccjin


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, False, id="no-land"),
    pytest.param({"land": {}}, False, id="no-jin-key"),
    pytest.param({"land": {"jin": 2}}, True, id="jin-integer-two"),
    pytest.param({"land": {"jin": 1}}, False, id="jin-integer-one"),
    pytest.param({"land": {"jin": 0, "root_files": ["jin.toml"]}}, False, id="jin-zero-with-jin-toml"),
    pytest.param({"land": {"jin": 1, "root_files": ["jin.toml"]}}, False, id="jin-one-with-jin-toml"),
    pytest.param({"land": {"root_files": ["jin.toml"]}}, True, id="unset-with-jin-toml"),
    pytest.param({"land": {"jin": "2", "root_files": ["jin.toml"]}}, True, id="jin-string-with-jin-toml"),
    pytest.param({"land": {"jin": "2"}}, False, id="jin-string-two"),
    pytest.param({"land": {"jin": True}}, False, id="jin-true"),
])
def test_jin2(manifest, expected):
    assert jin2(manifest) is expected


@pytest.mark.parametrize("landing,expected", [
    pytest.param(True, False, id="landing-jin-zero-with-jin-toml"),
    pytest.param(False, False, id="session-jin-zero-with-jin-toml"),
])
def test_runs_ccjin(landing, expected):
    manifest = {"land": {"jin": 0, "root_files": ["jin.toml"]}}
    team = SimpleNamespace(m=manifest)
    if landing:
        team.c = lambda key, default: manifest["land"].get(key, default)
    assert runs_ccjin(team) is expected
