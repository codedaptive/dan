# codechi:test zit
import json
import os
from functools import partial
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.team import RequestTeam
from dan.landing.checks import g7
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.publication import batch, gate, single
from dan.model.process import Result
from dan.program.landing import landing_ports
from dan.testing.check_marker import check_marker
from dan.testing.wujiflow import approved_landing, history_store, joined_request
from dan.wujiflow.api import Workflow
from landing_cases import case  # noqa: F401


@pytest.fixture
def publication_worktree(case, monkeypatch):
    ports, team = case
    git = ports.git_history
    git.init(str(team.repo))
    wuji = history_store(git, team.repo, {"a/file": "base\n"}, remote=False)
    wuji.initialize(team.repo, "main", team.integration, {"a": ["a"], "b": ["b"]})
    git.set_config(team.repo, "codeteam.publishPush", "false")
    joined_request(wuji, team.repo, path="a/file", text="change\n")
    squash = wuji.squash(team.repo, "a")["commit"]
    tip = approved_landing(wuji, team.repo, squash)
    ports.history_git = lambda args, folder: SimpleNamespace(stdout="base source\nsquash\n" if args[-1] == squash else "")
    ports.history = Workflow(git, git, wuji, ports.files, ports.clock, ports.proc, lambda: "", lambda: (1, ""),
                             team.root, {})
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    base = git.resolve(team.repo, "main")
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base, "refs/heads/integration": tip}})
    return ports, team, base, tip, squash


@pytest.mark.parametrize("grouped", [False, True], ids=["single", "batch"])
def test_checked_out_publication_preserves_landing(publication_worktree, capsys, grouped):
    ports, team, base, tip, squash = publication_worktree
    git = ports.git_history
    linked = team.root / "base-checkout"
    git.add_worktree(team.repo, str(linked), "main")
    member = {"change_id": "A", "zone": "a", "commit": squash}
    rec = {"batch": [member]} if grouped else member
    rec.update(base=base, g7_tested=tip, result_ids=["proof"])
    landing = team.dir / LANDING_FILE
    team.save_record(landing, rec)
    before = ports.files.read_text(landing)

    with pytest.raises(SystemExit) as stop:
        if grouped:
            batch.publish_batch(ports, team, rec, team.repo)
        else:
            single.publish_landing(ports, team, "A", rec, team.repo)

    assert stop.value.code == 3
    assert f"git -C {linked} switch --detach, then repeat the same command" in capsys.readouterr().err
    assert git.resolve(team.repo, "refs/heads/main") == base
    assert git.resolve(team.repo, "refs/heads/integration") == tip
    assert ports.files.read_text(landing) == before
    assert not [note for note in team.notifications if note[1] == "NOTE"]


@pytest.mark.parametrize("conflicted", [False, True], ids=["attached", "detach-fails"])
def test_publish_detaches_base_checkout(publication_worktree, capsys, conflicted):
    ports, team, base, tip, squash = publication_worktree
    git = ports.git_history
    git.checkout(team.repo, "main")
    if conflicted:
        git.working(team.repo).conflicts.append("a/file")
    rec = {"change_id": "A", "zone": "a", "commit": squash, "g7_tested": tip, "result_ids": ["proof"]}

    left, refusal, target = gate.publish(
        ports, team, rec, team.repo, base, recheck=True, passed=True, comments=False, no_new_failure=False
    )

    assert left == []
    if conflicted:
        assert refusal is not None and refusal.checked_out == (str(team.repo),)
        assert target is None
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1 and "NOTE" in lines[0] and str(team.repo) in lines[0]
        assert git.resolve(team.repo, "refs/heads/main") == base
    else:
        assert refusal is None and target == tip
        assert git.symbolic_ref(team.repo) is None
        assert git.resolve(team.repo, "HEAD") == base
        assert git.resolve(team.repo, "refs/heads/main") == tip


def test_g7_saves_only_the_tested_tip_and_ids(case, monkeypatch, capsys):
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
    assert "combined-tests-run: 1 of 1 steps passed" in capsys.readouterr().out.splitlines()
    assert [call[:4] for call in ports.jin.calls] == [("prove", team.root / INTEGRATION_FOLDER, "rit", "origin")]
    row = json.loads(ports.files.read_text(path))
    assert set(row) == {"time", "base", "position", "g7_started", "g7_pid", "g7_birth", "g7_tested", "result_ids"}
    assert row["g7_pid"] == ports.pid and row["g7_birth"] == marker["g7_birth"]
    assert row["g7_tested"] == tip and row["result_ids"]


@pytest.mark.parametrize("state", ["live", "dead", "zombie"])
def test_g7_run_respects_existing_marker(case, monkeypatch, capsys, state: str) -> None:
    ports, team = case
    ports.pid = check_marker(ports, "live")["g7_pid"]
    monkeypatch.setattr(gate, "integration_tip", lambda *_: "tip")
    path = team.dir / LANDING_FILE
    rec = {"time": "t", "base": "origin", "position": "tip",
           **check_marker(ports, "live" if state == "zombie" else state)}
    asked = []
    if state == "zombie":
        alive = ports.proc.pid_alive
        assert alive(rec["g7_pid"])
        monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, **kwargs: asked.append(pid) or (
            pid != rec["g7_pid"] and alive(pid, **kwargs)))
    team.save_record(path, rec)
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    saved = json.loads(ports.files.read_text(path))
    if state == "live":
        assert stop.value.code == 5
        assert (
            f"combined-tests-run: combined integration tests started at then "
            f"(combined-tests-run pid {rec['g7_pid']}) still run"
            in capsys.readouterr().err
        )
        assert saved == rec
        assert not ports.jin.calls
        return
    assert stop.value.code == 0
    assert [call[:4] for call in ports.jin.calls] == [("prove", team.root / INTEGRATION_FOLDER, "rit", "origin")]
    assert saved["g7_pid"] == ports.pid != rec["g7_pid"]
    assert saved["g7_birth"] == ports.proc.birth(ports.pid) is not None
    assert state != "zombie" or rec["g7_pid"] in asked


@pytest.mark.parametrize("steps,exit_code,expected", [
    pytest.param([{"step": "unit", "command": "printf '%s\\n' 'zone-tool: queued 3 s, ran 5 s (job a)' "
                                             "'zone-test: FAIL (exit 1); record /r.json'; exit 1"}], 3,
                 ["FAIL unit (0 s)", "  queued 3 s, ran 5 s",
                  "  | zone-tool: queued 3 s, ran 5 s (job a)",
                  "  | zone-test: FAIL (exit 1); record /r.json", "combined-tests-run: 0 of 1 steps passed"],
                 id="failed-step"),
    pytest.param([{"step": "unit", "command": "exit 0"}], 0,
                 ["PASS unit (0 s)", "combined-tests-run: 1 of 1 steps passed"], id="passing-step"),
    pytest.param([], 0, ["combined-tests-run: no combined integration test steps wait"], id="no-steps"),
])
def test_g7_run_prints_step_results(tmp_path, monkeypatch, steps, exit_code, expected):
    ports = landing_ports(tmp_path)
    ports.clock = FakeClock(100)
    ports.pid = os.getpid()
    lines = []
    ports.emit = lambda line, **kwargs: lines.append(line)
    team = SimpleNamespace(root=tmp_path, repo=tmp_path, dir=tmp_path / "land", manifest=tmp_path / "team.toml",
                           integration="integration", files=ports.files,
                           m={"env": {"TMPDIR": str(tmp_path)}}, cfg={"enabled": True})
    team.log = partial(RequestTeam.log, team)
    monkeypatch.setattr(ports.proc, "run", lambda argv, **kwargs: Result(0, b"tip\n"))
    team.dir.mkdir()
    (team.root / INTEGRATION_FOLDER).mkdir()
    (team.dir / LANDING_FILE).write_text(json.dumps({"time": "t", "g7": steps}))
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    assert stop.value.code == exit_code
    assert lines == expected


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
