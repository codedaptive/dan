# codechi:test zit
"""Read unit evidence, guard live work, and keep pending rechecks ordered."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue import units
from dan.landing.recheck import runner
from dan.landing.review import orders
from dan.landing.validation import stages
from dan.landing.validation.tier import alpha_cfg
from dan.model.process import Result
from dan.testing.landing_review import review_case
from dan.testing.validation import validation_inputs


def test_default_validation_runs_in_separate_local_clone(shared_files):
    team, ports = review_case(shared_files)
    team.m["land"] = {"enabled": True}
    ports.python, ports.entry = "python", "/bin/codeteam-land"
    tier = alpha_cfg(ports, team)
    assert tier["local"] and tier["steps"] and tier["suite"].endswith(" validate-suite")
    assert Path(tier["path"]) == team.dir / "validate"


@pytest.mark.parametrize("enabled", [True, False])
def test_keys_use_make_expansion_and_current_ownership(shared_files, monkeypatch, enabled):
    team, ports = review_case(shared_files)
    team.m = {"lanes": [{"name": "A", "owns": ["one", "two"]}], "env": {"CODETEAM_KINDS_BY_NAME": int(enabled)}}
    monkeypatch.setattr(units, "team_env", Mock(return_value={"CODETEAM_OWNS": "previous"}))
    monkeypatch.setattr(units, "unit_folders", Mock(return_value=["a", "b"]))

    def expand(request):
        assert request.env["CODETEAM_OWNS"] == ("one:two" if enabled else "previous")
        assert request.argv[-1] == "codeteam-unit-key"
        return 0, Result(0, f"ignored\nCODETEAM-UNIT-KEY={request.argv[-2]}\n".encode())

    ports.proc.programs["make"] = expand
    assert units.unit_step_keys(team, team.dir, "A", ports=ports) == ["DIR=a", "DIR=b"]


def test_loose_tests_compared_against_all_roots(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    team.m = {"env": {"CODETEAM_KINDS_BY_NAME": "1"}}
    team.zones = {"A": ["src", "elsewhere"]}
    monkeypatch.setattr(units, "test_folders", Mock(side_effect=[["src"], ["src", "other"]]))
    ports.loose_owned_tests = Mock(return_value=True)
    assert units.unit_folders(team, team.dir, "A", ["src/x"], ports=ports) == ["."]
    assert ports.loose_owned_tests.call_args.args[2] == ["src", "other"]


def test_lane_command_is_unit_evidence_only_for_its_group(shared_files):
    team, ports = review_case(shared_files)
    team.m["lanes"] = [{"name": "A", "test": "make a"}]
    assert units.unit_step_keys(team, team.dir, "A", ports=ports) == ["lane A"]
    assert units.lane_test_key("A", "integration") == "lane A test-group=integration"


def test_hold_list_release_clears_both_records(shared_files, capsys):
    team, ports = review_case(shared_files)
    team.save_wo({"wo": "w", "zone": "A"})
    path = team.dir / "queue/work.json"
    shared_files.write_text(path, json.dumps({"wos": ["w"], "hold": {"because": "quiet"}}))
    args = SimpleNamespace(wo="w", because=" waiting ", release=False)
    orders.cmd_wo_hold(team, args, ports=ports)
    assert team.wo("w")["held"]["because"] == "waiting"
    orders.cmd_wo_hold(team, SimpleNamespace(wo=None), ports=ports)
    assert "w  A  held" in capsys.readouterr().out
    args.release = True
    orders.cmd_wo_hold(team, args, ports=ports)
    assert "held" not in team.wo("w")
    assert "hold" not in json.loads(shared_files.read_text(path))
    with pytest.raises(SystemExit) as exc:
        orders.cmd_wo_hold(team, args, ports=ports)
    assert exc.value.code == 2


@pytest.mark.parametrize("because", [None, "", "  "])
def test_hold_requires_reason(shared_files, because):
    team, ports = review_case(shared_files)
    team.save_wo({"wo": "w"})
    with pytest.raises(SystemExit) as exc:
        orders.cmd_wo_hold(team, SimpleNamespace(wo="w", because=because, release=False), ports=ports)
    assert exc.value.code == 2 and "held" not in team.wo("w")


def test_stage_holders_include_legacy_sets_and_skip_self_dead_and_foreign():
    ports = validation_inputs()
    ports.proc.programs["land"] = lambda req: (30, Result(0))
    pid = ports.proc.spawn_detached(["land"])
    path = ports.root / "stages"
    ports.files.ensure_folder(path)
    row = {"stage": "Stage 2", "name": "check of a, b", "pid": pid}
    for index, record in enumerate((row, row | {"pid": ports.pid}, row | {"pid": 0},
                                    row | {"pid": str(pid)}, row | {"team": "other"})):
        ports.files.write_text(path / f"{index}.json", json.dumps(record))
    assert stages.stage_holders(ports, ports.root, "ours", ["b"]) == [row]


@pytest.mark.parametrize("move", [True, False])
def test_recheck_takes_pending_ancestors_or_move_alone(shared_files, monkeypatch, move):
    team, ports = review_case(shared_files)
    rows = [{"M": "finished", "done": "time"}, {"M": "one"}, {"M": "unrelated"}, {"M": "two"}]
    if move:
        rows.append({"M": "base", "move": True})
    monkeypatch.setattr(runner, "read_recheck", Mock(return_value=rows))
    monkeypatch.setattr(runner, "halted", Mock(return_value=False))
    monkeypatch.setattr(runner, "runner_unmoved", Mock(return_value=False))
    monkeypatch.setattr(runner, "git", lambda p, repo, cmd, flag, h, tip, **kw: SimpleNamespace(returncode=int(h == "unrelated")))
    assert runner.recheck_ready(team, ports=ports) == ([rows[-1]] if move else [rows[1], rows[3]])


@pytest.mark.parametrize("move", [True, False])
def test_findings_error_keeps_migration_pending_and_completes_ordinary_rows(shared_files, monkeypatch, move):
    team, ports = review_case(shared_files)
    rows = [dict(time="t1", wo="a", M="A", move=move, zones=["A"], files=["a"], overlapping=[])]
    if not move:
        rows.append(dict(time="t2", wo="b", M="B", zones=["B"], files=["b"], overlapping=[]))
    ports.itest_lock = Mock()
    ports.recheck_at = Mock(return_value={"time": "now", "tests": []})
    ports.recheck_slow_report = Mock()
    monkeypatch.setattr(runner, "apply_recheck_findings", Mock(side_effect=ValueError("bad finding")))
    completed = Mock()
    monkeypatch.setattr(runner, "complete_recheck", completed)
    runner.recheck_one(team, rows, ports=ports)
    assert [c.args[1] for c in completed.call_args_list] == ([] if move else rows)
    assert "bad finding" in team.log.call_args.args[0]["recheck_findings_error"]
    combined = ports.recheck_slow_report.call_args.args[-1]
    assert combined["M"] == rows[-1]["M"]
    if not move:
        assert combined["zones"] == ["A", "B"] and combined["files"] == ["a", "b"]
