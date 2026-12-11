"""API delta keeps its grep fallback when CodeGraph is unavailable."""
import importlib
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


@pytest.mark.parametrize("enabled, message", [
    pytest.param(True, "API delta: codegraph not installed, declarations matched by grep\n", id="missing-cli"),
    pytest.param(False, "", id="config-off"),
])
def test_api_delta_fail_soft(tmp_path, monkeypatch, capsys, enabled, message):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_api_delta_fail_soft")
    monkeypatch.setattr(cl, "CG", "missing-codegraph-for-test")
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    source = repo / "lib.rs"
    source.write_text("pub fn first() {}\npub fn second() {}\npub fn keep() {}\n")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "base")
    setup.git_out(repo, "branch", "integration")
    source.write_text("pub fn keep() {}\n")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "remove declarations")
    team = SimpleNamespace(repo=repo, zones={"app": ["."]}, landing="landing", integration="integration",
                           c=lambda key, default: enabled if key == "codegraph" else default)
    result = cl.api_delta(team, {"tree": str(repo), "zone": "app"})
    assert result == {"removed": ["fn first (lib.rs)", "fn second (lib.rs)"], "changed": [], "added": []}
    assert capsys.readouterr().out == message
