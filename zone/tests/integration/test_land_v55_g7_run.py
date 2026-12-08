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


@pytest.mark.parametrize("other, expected_ok, expected_lines", [
    ("true", True, ["SKIPPED skip", "PASS other"]),
    ("false", False, ["SKIPPED skip", "FAIL other"]),
], ids=["skip-and-pass", "skip-and-fail"])
def test_run_steps_skipped(tmp_path, monkeypatch, other, expected_ok, expected_lines):
    cl = setup.land_module(monkeypatch, tmp_path, "land_skipped_steps")
    ok, lines = cl.run_steps(tmp_path, [("skip", "echo no-check-to-run; exit 8"), ("other", other)],
                             dict(os.environ), concurrent=False)
    assert ok is expected_ok
    assert [line.rsplit(" (", 1)[0] for line in lines] == expected_lines


@pytest.mark.parametrize("steps, code, starts, exact, files, failed, failures, check_again", [
    pytest.param([setup.waits_for("alpha", "beta"), setup.waits_for("beta", "alpha")], 0,
                 ["PASS alpha ", "PASS beta "], [], ["alpha", "beta"], [], [], False, id="concurrent"),
    pytest.param([{"step": "good", "command": "true"}, {"step": "bad", "command": setup.FORTY_FINDINGS}], 3,
                 ["PASS good ", "FAIL bad "], ["  | src/a.py:1 finding", "  | src/a.py:40 finding"], [],
                 ["bad"], [{"step": "bad", "check": None, "tests": []}], False, id="failing-step-whole-output"),
    pytest.param([{"step": "compile app", "command": "true"}], 0,
                 ["PASS compile app "], [], [], [], [], True, id="ccjin-check-again"),
    pytest.param([{"step": "skip", "command": "echo no-check-to-run; exit 8"}], 0,
                 ["SKIPPED skip "], [], [], [], [], False, id="skipped"),
])
def test_g7_run(tmp_path, monkeypatch, capsys, steps, code, starts, exact, files, failed, failures, check_again):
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
    assert record.get("g7_failures") == failures
    if check_again:
        assert record["g7"] == [{"step": "compile app", "command": "true"}]
        assert record["g7_check_again"] is True
    lines = capsys.readouterr().out.splitlines()
    if starts == ["SKIPPED skip "]:
        assert not any(line.startswith("  | ") for line in lines)
    for start in starts:
        assert any(line.startswith(start) for line in lines), start
    for line in exact:
        assert line in lines, line
    for name in files:
        assert (folder / name).is_file()
