"""Absorb refuses the ccwuji history backend before calling jj."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_absorb")


@pytest.mark.parametrize("history", [pytest.param("ccwuji", id="ccwuji")])
def test_absorb_refuses_ccwuji(tmp_path, monkeypatch, history):
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        f'[land]\nv55 = true\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    for name in ("_jj", "_log"):
        monkeypatch.setattr(cl.codeteam_jj, name, Mock(side_effect=AssertionError("unexpected jj call")))

    with pytest.raises(SystemExit) as exc:
        cl.cmd_absorb(cl.Team(manifest), SimpleNamespace(wo="wo-1"))
    assert exc.value.code == 5


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
