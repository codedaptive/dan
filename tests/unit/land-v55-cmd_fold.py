import importlib
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_cmd_fold")


@pytest.mark.parametrize("history,code", [pytest.param("ccwuji", 5, id="ccwuji-no-jj")])
def test_cmd_fold(tmp_path, monkeypatch, history, code):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", lambda *a, **kw: pytest.fail("jj was called"))
    monkeypatch.setattr(cl.codeteam_jj, "_log", lambda *a, **kw: pytest.fail("jj log was called"))
    team = SimpleNamespace(repo=tmp_path, manifest=manifest, m={"land": {"history": history}}, v55=True)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_fold(team, SimpleNamespace(zone="web", wo=None))
    assert exc.value.code == code


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
