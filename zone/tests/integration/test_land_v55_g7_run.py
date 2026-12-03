"""G7 runs the stored landing steps concurrently in the integration folder."""
import importlib
import json
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("steps, code, starts, exact, files, failed, check_again", [
    pytest.param([setup.waits_for("alpha", "beta"), setup.waits_for("beta", "alpha")], 0,
                 ["PASS alpha ", "PASS beta "], [], ["alpha", "beta"], [], False, id="concurrent"),
    pytest.param([{"step": "good", "command": "true"}, {"step": "bad", "command": setup.FORTY_FINDINGS}], 3,
                 ["PASS good ", "FAIL bad "], ["  | src/a.py:1 finding", "  | src/a.py:40 finding"], [],
                 ["bad"], False, id="failing-step-whole-output"),
    pytest.param([{"step": "compile app", "command": "true"}], 0,
                 ["PASS compile app "], [], [], [], True, id="ccjin-check-again"),
])
def test_g7_run(tmp_path, monkeypatch, capsys, steps, code, starts, exact, files, failed, check_again):
    cl, team, folder = setup.g7_team(monkeypatch, tmp_path, steps)
    path = team.dir / cl.LANDING_FILE
    if check_again:
        team.cfg["root_files"] = ["jin.toml"]
        path.write_text(json.dumps({"base": "BASE", "changed": [], "g7": steps, "g7_check_again": True}))

    with pytest.raises(SystemExit) as result:
        cl.cmd_g7_run(team, SimpleNamespace())

    assert result.value.code == code
    record = json.loads(path.read_text())
    assert record["g7_failed"] == failed
    if check_again:
        assert record["g7"] == [{"step": "compile app", "command": "true"}]
        assert record["g7_check_again"] is True
    lines = capsys.readouterr().out.splitlines()
    for start in starts:
        assert any(line.startswith(start) for line in lines), start
    for line in exact:
        assert line in lines, line
    for name in files:
        assert (folder / name).is_file()
