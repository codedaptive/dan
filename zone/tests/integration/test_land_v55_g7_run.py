"""G7 runs the stored landing steps concurrently in the integration folder."""
import importlib
import json
import os
import shlex
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
fake_ccjin = setup.fake_ccjin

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


@pytest.mark.parametrize("initial, fresh, receipt, code, flaky_ok, expected_fresh", [
    pytest.param("flaky", "proven", None, 0, False, True, id="flaky-fresh-proven"),
    pytest.param("flaky", "flaky", None, 3, False, True, id="flaky-fresh-flaky"),
    pytest.param("flaky", "failed", None, 3, False, True, id="flaky-fresh-failed"),
    pytest.param("failed", "proven", "failed", 0, False, True, id="failed-receipt-fresh-proven"),
    pytest.param("broken", "proven", "broken", 0, False, True, id="broken-receipt-fresh-proven"),
    pytest.param("flaky", "proven", "flaky", 0, True, False, id="flaky-counts-no-fresh"),
    pytest.param("proven", "failed", "proven", 0, False, False, id="proven-receipt-no-fresh"),
])
def test_g7_run_ccjin_fresh(tmp_path, monkeypatch, fake_ccjin, initial, fresh, receipt, code, flaky_ok, expected_fresh):
    ccjin = fake_ccjin(initial, fresh, receipt, flaky_ok=flaky_ok)
    steps = [{"step": "ccjin app", "command": f"{shlex.quote(str(ccjin))} run --level integration app"}]
    cl, team, folder = setup.g7_team(monkeypatch, tmp_path, steps)
    team.cfg["root_files"] = ["jin.toml"]
    path = team.dir / cl.LANDING_FILE
    path.write_text(json.dumps({"base": "BASE", "changed": ["app/a.py"], "g7": steps, "g7_check_again": True}))

    with pytest.raises(SystemExit) as result:
        cl.cmd_g7_run(team, SimpleNamespace())

    calls = [json.loads(line) for line in (folder / "calls.jsonl").read_text().splitlines()]
    fresh_runs = [args for cwd, args in calls if args[:1] == ["run"] and "--fresh" in args]
    assert fresh_runs == ([["run", "--fresh", "X"]] if expected_fresh else [])
    assert all(cwd == str(folder) for cwd, _ in calls)
    assert result.value.code == code
    record = json.loads(path.read_text())
    assert record["g7_failed"] == ([] if code == 0 else ["ccjin app"])
    assert record["g7_failures"] == ([] if code == 0 else [{
        "step": "ccjin app", "check": "X", "tests": ["test_bad"] if fresh == "failed" else []}])


@pytest.mark.parametrize("verdict, check", [
    pytest.param("failed", "X", id="failed-check"),
    pytest.param("broken", "X", id="broken-check"),
    pytest.param("flaky", "X", id="flaky-check"),
    pytest.param("failed", None, id="failed-whole-step"),
    pytest.param("flaky", None, id="flaky-whole-step"),
])
def test_rerun_g7_steps_ccjin_fresh(tmp_path, monkeypatch, fake_ccjin, verdict, check):
    ccjin = fake_ccjin(verdict, "proven", receipt=verdict)
    steps = [{"step": "ccjin app", "command": f"{shlex.quote(str(ccjin))} run --level integration app"}]
    cl, team, folder = setup.g7_team(monkeypatch, tmp_path, steps)
    team.cfg["root_files"] = ["jin.toml"]
    entries = [{"step": "ccjin app", "check": check, "tests": []}]

    result = cl.rerun_g7_steps(team, folder, {"g7": steps}, entries)

    calls = [json.loads(line) for line in (folder / "calls.jsonl").read_text().splitlines()]
    fresh_runs = [args for cwd, args in calls if args[:1] == ["run"] and "--fresh" in args]
    assert fresh_runs == [["run", "--fresh", "X"]]
    assert all(cwd == str(folder) for cwd, _ in calls)
    assert result == []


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
