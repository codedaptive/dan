"""G7 runs the stored landing steps concurrently in the integration folder."""
import importlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_g7_run_starts_stored_steps_concurrently(tmp_path, monkeypatch, capsys):
    cl = setup.load_entry("cl_g7_run", run=None, env=setup.isolated_env(tmp_path / "home"),
                          clear=True, register=True)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "build-queue"))
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\nv55 = true\n')
    team = cl.Team(manifest, create=True)
    folder = team.root / cl.INTEGRATION_FOLDER
    folder.mkdir(parents=True)
    steps = []
    for name, other in (("alpha", "beta"), ("beta", "alpha")):
        command = (f': > {name}; i=0; while [ ! -f {other} ] && [ "$i" -lt 200 ]; '
                   f'do sleep 0.1; i=$((i + 1)); done; [ -f {other} ]')
        steps.append({"step": name, "command": command})
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"g7": steps}))

    with pytest.raises(SystemExit) as result:
        cl.cmd_g7_run(team, SimpleNamespace())

    assert result.value.code == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("PASS alpha ") for line in lines)
    assert any(line.startswith("PASS beta ") for line in lines)
    assert (folder / "alpha").is_file()
    assert (folder / "beta").is_file()
