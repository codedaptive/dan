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


def _waits_for(name, other):
    """A step that makes its file, then passes only once the other step's file exists: both pass only side by side."""
    return {"step": name, "command": (f': > {name}; i=0; while [ ! -f {other} ] && [ "$i" -lt 200 ]; '
                                      f'do sleep 0.1; i=$((i + 1)); done; [ -f {other} ]')}


# A failing step that prints 40 findings: line 1 sits outside step_results' last-30-line tail.
FORTY_FINDINGS = 'i=1; while [ $i -le 40 ]; do echo "src/a.py:$i finding"; i=$((i+1)); done; exit 1'


@pytest.mark.parametrize("steps, code, starts, exact, files", [
    pytest.param([_waits_for("alpha", "beta"), _waits_for("beta", "alpha")], 0, ["PASS alpha ", "PASS beta "], [],
                 ["alpha", "beta"], id="concurrent"),
    pytest.param([{"step": "good", "command": "true"}, {"step": "bad", "command": FORTY_FINDINGS}], 3,
                 ["PASS good ", "FAIL bad "], ["  | src/a.py:1 finding", "  | src/a.py:40 finding"], [],
                 id="failing-step-whole-output"),
])
def test_g7_run_starts_stored_steps_concurrently(tmp_path, monkeypatch, capsys, steps, code, starts, exact, files):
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
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"g7": steps}))

    with pytest.raises(SystemExit) as result:
        cl.cmd_g7_run(team, SimpleNamespace())

    assert result.value.code == code
    lines = capsys.readouterr().out.splitlines()
    for start in starts:
        assert any(line.startswith(start) for line in lines), start
    for line in exact:
        assert line in lines, line
    for name in files:
        assert (folder / name).is_file()
