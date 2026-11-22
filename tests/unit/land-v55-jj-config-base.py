"""jj_config passes the manifest's base bookmark to write_config, which makes it an immutable head."""
import importlib
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")


@pytest.fixture
def configure(monkeypatch, tmp_path):
    cl = setup.load_entry("cl_v55_jj_config_base")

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


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"base": "develop/1.1.x"}, "develop/1.1.x", id="manifest-base"),
    pytest.param({}, "main", id="default-base"),
    pytest.param({"mode": "lab", "base": "trunk-x", "land": {"integration": "lab-int"}}, "trunk-x", id="lab-base"),
])
def test_base_bookmark(configure, manifest, expected):
    _, (args, kwargs) = configure(manifest)
    assert kwargs.get("base_bookmark") == expected
    assert "base_bookmark" in kwargs
    assert len(args) == 1


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
