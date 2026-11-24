"""G7 runs the stored landing steps concurrently in the integration folder."""
import importlib
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("steps, code, starts, exact, files", [
    pytest.param([setup.waits_for("alpha", "beta"), setup.waits_for("beta", "alpha")], 0,
                 ["PASS alpha ", "PASS beta "], [], ["alpha", "beta"], id="concurrent"),
    pytest.param([{"step": "good", "command": "true"}, {"step": "bad", "command": setup.FORTY_FINDINGS}], 3,
                 ["PASS good ", "FAIL bad "], ["  | src/a.py:1 finding", "  | src/a.py:40 finding"], [],
                 id="failing-step-whole-output"),
])
def test_g7_run(tmp_path, monkeypatch, capsys, steps, code, starts, exact, files):
    cl, team, folder = setup.g7_team(monkeypatch, tmp_path, steps)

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
