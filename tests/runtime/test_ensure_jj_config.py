from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("v55", [True, False], ids=["v55-on", "v55-off"])
def test_ensure_jj_config(runtime_codeteam, monkeypatch, v55):
    team = SimpleNamespace(manifest=Path("/fixture/team.toml"), m={"land": {"v55": v55}})

    def unexpected_run(*args, **kwargs):
        raise AssertionError("ensure_jj_config must not run a subprocess")

    monkeypatch.setattr(runtime_codeteam.subprocess, "run", unexpected_run)
    assert runtime_codeteam.ensure_jj_config(team) is None
