"""G7 failure attribution to the checks cover on a real landing."""
import importlib
import json
import os
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
cover_landing, cover_ccjin, fake_ccjin = setup.cover_landing, setup.cover_ccjin, setup.fake_ccjin
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("failure", [pytest.param("a/file:1 bad", id="owned-path-outside-check-cover")])
def test_fail_landing_outside_cover(cover_landing, cover_ccjin, capsys, failure):
    land, team, folder, rec, squashes = cover_landing(("a",))
    rec["g7"] = [{"step": "ccjin", "command": f"{cover_ccjin} run --level integration b/file"}]
    rec["g7_failures"] = [{"step": "ccjin", "check": "X", "tests": []}]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    land.fail_landing(team, rec, folder, [failure])

    assert "base run:" in capsys.readouterr().out
    assert land.approved_commit(team, "a", squashes["a"]["commit"]) == squashes["a"]["commit"]
    assert not any(c.args[:2] == ("Coord-a", "REQUEST") for c in team.notify.call_args_list)


@pytest.mark.parametrize("check", [pytest.param("X", id="base-passing-check-outside-cover")])
def test_off_path_failure_single_outside_cover(cover_landing, cover_ccjin, check):
    land, team, folder, rec, squashes = cover_landing(("a",))
    rec["g7"] = [{"step": "ccjin", "command": f"{cover_ccjin} run --level integration b/file"}]
    rec["g7_failures"] = [{"step": "ccjin", "check": check, "tests": []}]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    land.off_path_failure(team, rec, folder, "land-verdict", ["a/file:1 bad"], [])

    assert land.approved_commit(team, "a", squashes["a"]["commit"]) == squashes["a"]["commit"]
    assert squashes["a"]["change_id"] in land.squash_holds(team)
    assert any(c.args[:2] == ("orc", "REQUEST") for c in team.notify.call_args_list)
    assert not any(c.args[:2] == ("Coord-a", "REQUEST") for c in team.notify.call_args_list)


@pytest.mark.parametrize("check", [pytest.param("X", id="only-covered-group-tried")])
def test_off_path_failure_one_out_cover(cover_landing, cover_ccjin, check):
    land, team, folder, rec, squashes = cover_landing(("a", "b"))
    rec["g7"] = [{"step": "ccjin", "command": f"{cover_ccjin} run --level integration b/file"}]
    rec["g7_failures"] = [{"step": "ccjin", "check": check, "tests": []}]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    land.off_path_failure(team, rec, folder, "land-verdict", ["elsewhere:1 bad"], [])

    requests = [c.args[0] for c in team.notify.call_args_list if c.args[1] == "REQUEST"]
    assert "Coord-a" not in requests
    assert "Coord-b" in requests
    assert land.approved_commit(team, "a", squashes["a"]["commit"]) == squashes["a"]["commit"]
    assert land.approved_commit(team, "b", squashes["b"]["commit"]) is None


@pytest.mark.parametrize("verdict", [pytest.param("failed", id="failed-base-receipt")])
def test_base_run_failed_receipt_fresh(cover_landing, fake_ccjin, monkeypatch, verdict):
    land, team, folder, rec, _ = cover_landing(("a",))
    ccjin = fake_ccjin(verdict, "proven", receipt=verdict)
    monkeypatch.setenv("PATH", f"{ccjin.parent}:{os.environ.get('PATH', os.defpath)}")
    rec["g7"] = [{"step": "ccjin", "command": f"{ccjin} run --level integration a/file"}]
    entry = {"step": "ccjin", "check": "X", "tests": ["test_bad"]}
    rec["g7_failures"] = [entry]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    assert land.base_run(team, rec, folder) == ([entry], True)
    calls = [json.loads(line) for line in (folder / "calls.jsonl").read_text().splitlines()]
    assert [args for _, args in calls if args[:1] == ["run"] and "--fresh" in args] == [["run", "--fresh", "X"]]
    assert all(cwd == str(folder) for cwd, _ in calls)


@pytest.mark.parametrize("change", [pytest.param("rename", id="rename-out-of-cover")])
def test_fail_landing_rename_out_of_cover(cover_landing, cover_ccjin, change):
    land, team, folder, rec, squashes = cover_landing(("b",), change=change)
    rec["g7"] = [{"step": "ccjin", "command": f"{cover_ccjin} run --level integration b/file"}]
    rec["g7_failures"] = [{"step": "ccjin", "check": "X", "tests": []}]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    land.fail_landing(team, rec, folder, ["b/file:1 bad"])

    assert land.approved_commit(team, "b", squashes["b"]["commit"]) is None
    assert any(c.args[:2] == ("Coord-b", "REQUEST") for c in team.notify.call_args_list)
    assert squashes["b"]["change_id"] not in land.squash_holds(team)


@pytest.mark.parametrize("change", [pytest.param("also", id="also-input-after-base-backout")])
def test_off_path_failure_also_input_on_landing(cover_landing, cover_ccjin, change):
    land, team, folder, rec, squashes = cover_landing(("a",), change=change)
    cover_ccjin.write_text(f'''#!{sys.executable}
import json, sys
from pathlib import Path
args = sys.argv[1:]
check = {{"id": "X", "verdict": "proven", "covers": ["b"], "failures": [], "flaky": []}}
selected = args[0] == "checks" or (args[0] == "status" and "a/also" in args and Path("a/also").is_file())
print(json.dumps({{"checks": [check] if selected else []}}))
''')
    rec["g7"] = [{"step": "ccjin", "command": f"{cover_ccjin} run --level integration b/file"}]
    rec["g7_failures"] = [{"step": "ccjin", "check": "X", "tests": []}]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    land.off_path_failure(team, rec, folder, "land-verdict", ["elsewhere:1 bad"], [])

    assert land.approved_commit(team, "a", squashes["a"]["commit"]) is None
    assert any(c.args[:2] == ("Coord-a", "REQUEST") for c in team.notify.call_args_list)
    assert squashes["a"]["change_id"] not in land.squash_holds(team)
