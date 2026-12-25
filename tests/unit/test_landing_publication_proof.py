# codechi:test zit
import json
import os
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.landing.checks import g7
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.publication import gate
from dan.program.landing import landing_ports
from dan.testing.check_marker import check_marker
from landing_cases import case  # noqa: F401


def test_g7_saves_only_the_tested_tip_and_ids(case, monkeypatch):
    ports, team = case
    marker = check_marker(ports, "live")
    ports.pid = marker["g7_pid"]
    tip = "tip"
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    path = team.dir / LANDING_FILE
    team.save_record(path, {"time": "t", "base": "origin", "position": tip, "g7": [{"step": "legacy"}]})
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    assert stop.value.code == 0
    assert [call[:4] for call in ports.jin.calls] == [("prove", team.root / INTEGRATION_FOLDER, "rit", "origin")]
    row = json.loads(ports.files.read_text(path))
    assert set(row) == {"time", "base", "position", "g7_started", "g7_pid", "g7_birth", "g7_tested", "result_ids"}
    assert row["g7_pid"] == ports.pid and row["g7_birth"] == marker["g7_birth"]
    assert row["g7_tested"] == tip and row["result_ids"]


@pytest.mark.parametrize("state", ["live", "dead"])
def test_g7_run_respects_existing_marker(case, monkeypatch, capsys, state: str) -> None:
    ports, team = case
    ports.pid = check_marker(ports, "live")["g7_pid"]
    monkeypatch.setattr(gate, "integration_tip", lambda *_: "tip")
    path = team.dir / LANDING_FILE
    rec = {"time": "t", "base": "origin", "position": "tip", **check_marker(ports, state)}
    team.save_record(path, rec)
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    saved = json.loads(ports.files.read_text(path))
    if state == "live":
        assert stop.value.code == 5
        assert (
            f"combined-tests-run: combined integration tests started at then "
            f"(combined-tests run pid {rec['g7_pid']}) still run"
            in capsys.readouterr().err
        )
        assert saved == rec
        assert not ports.jin.calls
        return
    assert stop.value.code == 0
    assert [call[:4] for call in ports.jin.calls] == [("prove", team.root / INTEGRATION_FOLDER, "rit", "origin")]
    assert saved["g7_pid"] == ports.pid != rec["g7_pid"]
def test_g7_run_prints_failure_timing_before_full_output(tmp_path):
    ports = landing_ports(tmp_path)
    ports.clock = FakeClock(100)
    ports.pid = os.getpid()
    lines = []
    ports.emit = lambda line, **kwargs: lines.append(line)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path / "land", manifest=tmp_path / "team.toml",
                           m={"env": {"TMPDIR": str(tmp_path)}}, cfg={"enabled": True})
    team.dir.mkdir()
    (team.root / INTEGRATION_FOLDER).mkdir()
    command = ("printf '%s\\n' 'zone-tool: queued 3 s, ran 5 s (job a)' "
               "'zone-test: FAIL (exit 1); record /r.json'; exit 1")
    (team.dir / LANDING_FILE).write_text(json.dumps({"time": "t", "g7": [{"step": "unit", "command": command}]}))
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    assert stop.value.code == 3
    assert lines == ["FAIL unit (0 s)", "  queued 3 s, ran 5 s",
                     "  | zone-tool: queued 3 s, ran 5 s (job a)",
                     "  | zone-test: FAIL (exit 1); record /r.json", "g7-run: 0 of 1 steps passed"]


@pytest.mark.parametrize("comments", [True, False])
def test_publication_requires_live_proof(case, comments, monkeypatch):
    ports, team = case
    tip = "tip"
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    rec = {"change_id": "A", "commit": "squash", "zone": "app"}
    ports.jin.files["src"] = "bad"
    with pytest.raises(SystemExit) as stop:
        gate.publish(
            ports, team, rec, team.repo, "base", recheck=True, passed=True, comments=comments, no_new_failure=False
        )
    assert stop.value.code == 3
    assert [call[2] for call in ports.jin.calls] == (["rit"] if comments else [])


def test_moved_tip_cannot_borrow_evidence(case, monkeypatch):
    ports, team = case
    monkeypatch.setattr(gate, "integration_tip", lambda *_: "new")
    with pytest.raises(SystemExit) as stop:
        gate.publish(
            ports,
            team,
            {"g7_tested": "old"},
            team.repo,
            "base",
            recheck=True,
            passed=True,
            comments=False,
            no_new_failure=False,
        )
    assert stop.value.code == 3 and not ports.jin.calls


@pytest.mark.parametrize("comments", [False, True])
@pytest.mark.parametrize("move", [False, True])
def test_proven_tip_is_published_under_approval_lock(case, monkeypatch, move, comments):
    ports, team = case
    tip = "tip"
    ports.history.wuji.trees[tip] = {}
    views = iter([tip, tip, tip, "raced" if move else tip])
    monkeypatch.setattr(gate, "integration_tip", lambda *_: next(views))
    published = []

    def publish(folder, base, integration, expected):
        assert ports.files.lock(team.dir / "approvals.lock", timeout=0) is None
        assert ports.history.wuji.evidence[tip] == {"ccjin-proven"}
        published.append((folder, base, integration, expected))
        return tip

    ports.history.publish = publish
    rec = {"change_id": "A", "commit": "squash", "zone": "app"}

    if not comments:
        assert gate.prove_landing(ports, team, team.repo, rec)

    def attempt():
        return gate.publish(
            ports, team, rec, team.repo, "base", recheck=True, passed=not comments, comments=comments, no_new_failure=False
        )

    if move:
        with pytest.raises(SystemExit) as stop:
            attempt()
        assert stop.value.code == 3 and not published
    else:
        assert attempt() == ([], None, tip)
        assert published == [(team.repo, "main", "integration", "base")]
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]
    token = ports.files.lock(team.dir / "approvals.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_failed_g7_keeps_ids_without_a_passing_marker(case, monkeypatch):
    ports, team = case
    ports.jin.files["src"] = "bad"
    tip = "tip"
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    rec = {"g7_tested": tip}
    assert not gate.prove_landing(ports, team, team.repo, rec)
    assert rec == {"result_ids": ["0000000000000001"]}


def test_legacy_g7_marker_cannot_authorize_switched_publish(case, monkeypatch):
    ports, team = case
    tip = "tip"
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    with pytest.raises(SystemExit) as stop:
        gate.publish(
            ports,
            team,
            {"g7_tested": tip},
            team.repo,
            "base",
            recheck=True,
            passed=True,
            comments=False,
            no_new_failure=False,
        )
    assert stop.value.code == 3 and not ports.jin.calls
