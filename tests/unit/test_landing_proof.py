# codechi:test rit
"""Team gates over the Jin port."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.landing.checks import g7, proof
from dan.landing.checks.selection import zone_test_files
from dan.landing.checks.slots import check_slot_steps
from dan.landing.folders import zit
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.publication import gate
from dan.model.process import Result
from dan.testing.g7_marker import g7_marker
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    return ports, team


@pytest.mark.parametrize("refusal", ["adapter-base-refusal: listing crosses folders"], ids=["jin-exit-5"])
def test_gate_stops_when_jin_cannot_answer(case, monkeypatch, capsys, refusal):
    ports, team = case
    prove = Mock(return_value={"exit": 5, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
                               "tests": [], "refusal": refusal, "findings": [], "feedback": []})
    monkeypatch.setattr(ports.jin, "prove", prove)
    with pytest.raises(SystemExit) as stop:
        proof.gate(ports, team, team.repo, level="zit")
    assert stop.value.code == 3
    assert "Jin could not answer: adapter-base-refusal: listing crosses folders" in capsys.readouterr().err
    assert prove.call_count == 1


def test_request_uses_locked_zone_tip_without_groups(case):
    ports, team = case
    rec = {"tree": "/request", "wo": "R"}
    proof.request_gate(ports, team, rec, "zone-sha")
    ((verb, folder, level, base, within, env),) = ports.jin.calls
    assert (verb, folder, level, base) == ("prove", Path("/request"), "zut", "zone-sha")
    assert "GROUP" not in env and "CODETEAM_TEST_GROUP" not in env
    assert rec == {"tree": "/request", "wo": "R", "result_ids": ["0000000000000001"]}


@pytest.mark.parametrize("recorded,exit_code", [(True, 1), (False, 3)])
def test_refused_request_stays_in_its_folder(case, recorded, exit_code, capsys, monkeypatch):
    ports, team = case
    ports.jin.recorded = recorded
    ports.jin.files["src"] = "bad"
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"ok"
    git.stage(repo)
    tip = git.commit(repo, "base")
    original = ports.jin.prove

    def prove(root, **kwargs):
        if root == Path("/request"):
            return original(root, **kwargs)
        ports.jin.files["src"] = "ok"
        return original(root, **kwargs)

    monkeypatch.setattr(ports.jin, "prove", prove)
    with pytest.raises(SystemExit) as stop:
        proof.request_gate(ports, team, {"tree": "/request", "wo": "R"}, tip)
    assert stop.value.code == exit_code
    assert set(team.wo("R")) == {"wo", "tree", "result_ids"}
    if not recorded:
        assert len(ports.jin.calls) == 1
        assert "codechi:test" in capsys.readouterr().err


def test_g4_never_accepts_fresh_or_writes_receipts(case):
    ports, team = case
    assert zit._gate(ports, team, team.repo, "app", ("commit", ()), {}) is None
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "zit")]
    row = json.loads(ports.files.read_text(team.dir / "landed.log"))
    assert set(row) == {"time", "zit", "commit", "result_ids"}


def test_g7_saves_only_the_tested_tip_and_ids(case, monkeypatch):
    ports, team = case
    marker = g7_marker(ports, "live")
    ports.pid = marker["g7_pid"]
    tip = "tip"
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    path = team.dir / LANDING_FILE
    team.save_record(path, {"time": "t", "base": "origin", "position": tip, "g7": [{"step": "legacy"}],
                            "g7_result": {"steps": [{"step": "legacy", "outcome": "PASS"}], "passed": 1, "failed": 0}})
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    assert stop.value.code == 0
    assert [call[:4] for call in ports.jin.calls] == [("prove", team.root / INTEGRATION_FOLDER, "rit", "origin")]
    row = json.loads(ports.files.read_text(path))
    assert set(row) == {"time", "base", "position", "g7_started", "g7_pid", "g7_birth", "g7_tested", "result_ids"}
    assert row["g7_pid"] == ports.pid and row["g7_birth"] == marker["g7_birth"]
    assert row["g7_tested"] == tip and row["result_ids"]


@pytest.mark.parametrize("scenario", ["plans-and-runs", "runs-and-fails", "empty-plan", "changed-between"],
                         ids=["plans-and-runs", "runs-and-fails", "empty-plan", "changed-between"])
def test_g7_run_plans_missing_steps(case, capsys, scenario):
    ports, team = case
    ports.pid = g7_marker(ports, "live")["g7_pid"]
    team.m["land"].update({"jin": 0, "check": "", "test_owners": "test-owners.json"})
    team.zones = {"app": []}
    team.files.write_text(team.repo / "test-owners.json", json.dumps({"lanes": {"app": []}}))
    ports.rit_roots = Mock()
    path = team.dir / LANDING_FILE
    changed = [] if scenario == "empty-plan" else ["README.md"]
    record = {
        "time": "t",
        "base": "origin",
        "position": "tip",
        "changed": changed,
        "batch": [{"changed": changed}],
    }
    team.save_record(path, record)
    planned = [{"step": "app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; run tests\n)"}]
    runs = []

    def shell(invocation):
        runs.append(invocation)
        if scenario == "runs-and-fails":
            return 0, Result(1)
        return 0, Result(0, b"zone-test: PASS (exit 0, 1.0s); record .test-record-0271a3d94d89.json\n")

    ports.proc.programs["/bin/sh"] = shell
    if scenario in ("plans-and-runs", "runs-and-fails"):
        ports.zone_steps = lambda *args, **kwargs: [("app", "run tests")]
    elif scenario == "changed-between":
        def zone_steps(*args, **kwargs):
            changed_record = json.loads(ports.files.read_text(path))
            changed_record["time"] = "later"
            team.save_record(path, changed_record)
            return [("app", "run tests")]

        ports.zone_steps = zone_steps

    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)

    row = json.loads(ports.files.read_text(path))
    if scenario == "plans-and-runs":
        assert stop.value.code == 0
        assert row.get("g7") == planned and row.get("g7_failed") == []
        assert runs[0].cwd == team.root / INTEGRATION_FOLDER
        assert runs[0].argv == ("/bin/sh", "-c", planned[0]["command"])
        assert capsys.readouterr().out.splitlines()[-1] == "g7-run: 1 of 1 steps passed"
        assert row["g7_result"] == {
            "steps": [{"step": "app", "outcome": "PASS", "records": [".test-record-0271a3d94d89.json"]}],
            "passed": 1, "failed": 0,
        }
    elif scenario == "runs-and-fails":
        assert stop.value.code == 3
        assert row.get("g7_failed") == ["app"]
        assert row["g7_result"] == {
            "steps": [{"step": "app", "outcome": "FAIL"}], "passed": 0, "failed": 1,
        }
    elif scenario == "empty-plan":
        assert stop.value.code == 0
        assert row.get("g7") == [] and "g7_started" not in row
        assert capsys.readouterr().out.splitlines()[-1] == "g7-run: no G7 steps wait"
    else:
        assert stop.value.code == 3
        assert "g7-run: the waiting landing changed" in capsys.readouterr().err
        assert "g7" not in row and not runs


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


@pytest.mark.parametrize("passed", [True, False])
def test_queue_requires_proof_before_returning_empty_steps(case, monkeypatch, passed):
    from dan.landing.recheck import results

    ports, team = case
    if not passed:
        ports.jin.files["src"] = "bad"
    tip = "tip"
    monkeypatch.setattr(results, "out", lambda *_: tip)
    if passed:
        assert results.recheck_steps(team, team.repo, (), ports=ports) == ([], [])
    else:
        with pytest.raises(SystemExit) as stop:
            results.recheck_steps(team, team.repo, (), ports=ports)
        assert stop.value.code == 3
    stored = json.loads(ports.files.read_text(team.dir / "integration-results.jsonl"))
    assert stored["M"] == tip and set(stored) == {"time", "M", "result_ids"}
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]


@pytest.mark.parametrize(
    "ancestor,conflict,expected_exit,expected_proofs,expected_joins,expected_rebases,expected_boundary",
    [
        (True, False, None, ["tip"], [["tip"]], 0, "tip"),
        (False, False, None, ["tip"], [[], ["tip"]], 1, "tip"),
        (False, True, 2, [], [[]], 1, "old"),
    ],
    ids=["on-tip", "old-base", "old-base-conflict"],
)
def test_join_proves_each_moved_tree_before_join(
    case, monkeypatch, ancestor, conflict, expected_exit, expected_proofs, expected_joins,
    expected_rebases, expected_boundary,
):
    from contextlib import nullcontext
    from types import SimpleNamespace

    from dan.landing.folders import join

    ports, team = case
    team.save_wo({"wo": "R", "zone": "app", "bookmark": "zone/app", "tree": str(team.repo),
                  "workspace": "R", "zone_boundary": "old"})
    ports.git_history.init(str(team.repo))
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.join_base = lambda base: {}
    ports.not_joined = lambda *_: False
    ports.request_partners = lambda *_: []
    ports.zone_set = lambda *_: None
    monkeypatch.setattr(join, "join_view", lambda *_: ([], ["app"], None))

    def git(p, tree, op, *args, **kwargs):
        if op == "merge-base":
            return SimpleNamespace(returncode=0 if ancestor else 1, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout={"zone/app": "tip", "HEAD": "request"}[args[0]])

    monkeypatch.setattr(join, "git", git)
    monkeypatch.setattr("dan.landing.folders.behind_zone.git", git)
    monkeypatch.setattr(join, "uncommitted", lambda *a, **k: "")
    monkeypatch.setattr(join, "require_tool_check", lambda *_: {})
    monkeypatch.setattr(join, "passing_tool_check", lambda *_: {})
    monkeypatch.setattr(join, "carry_tool_check", lambda *_: True)
    monkeypatch.setattr(join, "finish_joined_folder", lambda *_: True)
    joins = []

    def move(*args, **kwargs):
        joins.append([call[3] for call in ports.jin.calls])
        if not ancestor and len(joins) == 1:
            return SimpleNamespace(status="conflicted" if conflict else "moved",
                                   conflicts={"commit": ["app/file"]} if conflict else {})
        return SimpleNamespace(status="joined", conflicts={})

    ports.history.join = move
    exit_code = None
    try:
        join.cmd_join(ports, team, SimpleNamespace(wo="R"))
    except SystemExit as error:
        exit_code = error.code
    assert exit_code == expected_exit
    assert [call[3] for call in ports.jin.calls] == expected_proofs
    assert joins == expected_joins
    saved = team.wo("R")
    assert saved.get("rebases", 0) == expected_rebases
    assert saved["zone_boundary"] == expected_boundary


def test_slow_zone_keeps_only_store_references(case):
    ports, team = case

    def slow(inputs):
        ports.clock.sleep(901)
        return True

    ports.jin = FakeJin(ports.clock, {"tests::slow": Check((), slow)})
    assert not proof.gate(ports, team, team.repo, level="zit", timing=("G4", "commit", "app"))["exit"]
    (entry,) = json.loads(ports.files.read_text(team.dir / "slow-tests.json"))
    assert entry["zone"] == "app" and entry["result_ids"] == ["0000000000000001"]
    assert "total_s" not in entry and entry["steps"] == [{"step": "tests::slow"}]
    row = json.loads(ports.files.read_text(team.dir / "landed.log"))
    assert set(row) == {"time", "stage", "commit", "result_ids"}
    assert team.notifications[0][0] == "Coord-app"


@pytest.mark.parametrize(
    "manifest,zones,zone,globs,files,expected",
    [
        (
            {"lanes": [{"name": "app", "path": "app"}, {"name": "sub", "path": "app/sub"}]},
            {"app": ["app"], "sub": ["app/sub"]},
            "app",
            [],
            ["app/tests/test_z.py", "app/sub/tests/test_nested.py", "app/test_a.py", "other/test_x.py"],
            ["app/test_a.py", "app/tests/test_z.py"],
        ),
        (
            {
                "lanes": [
                    {"name": "app", "path": ".", "owns": ["src/app", "tests/app"]}
                ]
            },
            {"app": ["src/app", "tests/app"]},
            "app",
            [],
            ["tests/other/test_x.py", "tests/app/test_z.py", "src/app/test_a.py"],
            ["src/app/test_a.py", "tests/app/test_z.py"],
        ),
        (
            {"lanes": [{"name": "app", "path": "app"}], "orchestrator_owns": ["tests/integration", "tools/*"]},
            {"app": ["app"]},
            "orc",
            [],
            ["app/tests/test_x.py", "tests/integration/test_z.py", "tools/test_a.py", "other/test_x.py"],
            ["tests/integration/test_z.py", "tools/test_a.py"],
        ),
        (
            {"lanes": [{"name": "app", "path": "app"}]},
            {"app": ["app"]},
            "app",
            ["app/specs/*.case"],
            ["app/specs/example.case", "app/src/main.py", "other/specs/example.case"],
            ["app/specs/example.case"],
        ),
        (
            {"lanes": [{"name": "app", "path": "app"}]},
            {"app": ["app"]},
            "app",
            [],
            ["app/main.py", "app/src/core.py", "other/test_x.py"],
            [],
        ),
    ],
    ids=["folder-nested", "owns", "orc", "test-glob", "source-only"],
)
def test_zone_test_files(case, manifest, zones, zone, globs, files, expected):
    ports, team = case
    team.m.update(manifest)
    team.m["land"]["test_globs"] = globs
    team.zones = zones
    assert zone_test_files(ports, team, zone, files) == expected


@pytest.mark.parametrize(
    "target, command, expected",
    [
        (False, "", None),
        (True, "", ""),
        (False, "{root}/run {home}/tool", "/team/run /team/team/tool"),
    ],
)
def test_check_slot_expands_only_configured_command(case, target, command, expected):
    ports, team = case
    team.zones = {"app": ["app"]}
    team.m["env"]["ZONE_CHECK_CMD"] = command
    team.m["land"]["check"] = "ignored"

    def make(invocation):
        assert invocation.argv == ("make", "-n", "--no-print-directory", "check")
        return 0, Result(0) if target else Result(2, stderr=b"No rule to make target 'check'")

    ports.proc.programs["make"] = make
    result = check_slot_steps(ports, team, team.repo, ["app"])
    assert result == (
        None
        if expected is None
        else [("compile app (app)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='{expected}' /bin/zone-tool check app")]
    )


def test_failed_g7_keeps_ids_without_a_passing_marker(case, monkeypatch):
    ports, team = case
    ports.jin.files["src"] = "bad"
    tip = "tip"
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    rec = {"g7_tested": tip}
    assert not gate.prove_landing(ports, team, team.repo, rec)
    assert rec["result_ids"] == ["0000000000000001"]
    assert isinstance(rec.get("g7_jin_failed"), list) and rec["g7_jin_failed"]
    assert all(isinstance(line, str) for line in rec["g7_jin_failed"])
    assert "g7_tested" not in rec


def test_validation_suite_uses_folder_proof(case):
    from dan.landing.review.validation import cmd_validate_suite

    ports, team = case
    ports.cwd = lambda: team.repo
    with pytest.raises(SystemExit) as stop:
        cmd_validate_suite(team, None, ports=ports)
    assert stop.value.code == 0
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]


def test_recheck_routes_live_failures_without_a_run_log(case):
    from dan.landing.recheck.results import recheck_result

    ports, team = case
    ports.jin.files["src"] = "bad"
    row = {"M": "tip", "wo": "w", "zones": ["app"], "overlapping": False}
    result = recheck_result(team, team.repo, row, ports=ports)
    assert result["tests"] == [{"name": "suite", "result": "fail", "result_id": result["result_ids"][0]}]
    assert not ports.files.exists(team.dir / "recheck-logs")
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]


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


@pytest.mark.parametrize("passed", [True, False])
def test_queue_requires_proof_before_returning_empty_steps(case, monkeypatch, passed):
    from dan.landing.recheck import results

    ports, team = case
    if not passed:
        ports.jin.files["src"] = "bad"
    tip = "tip"
    monkeypatch.setattr(results, "out", lambda *_: tip)
    if passed:
        assert results.recheck_steps(team, team.repo, (), ports=ports) == ([], [])
    else:
        with pytest.raises(SystemExit) as stop:
            results.recheck_steps(team, team.repo, (), ports=ports)
        assert stop.value.code == 3
    stored = json.loads(ports.files.read_text(team.dir / "integration-results.jsonl"))
    assert stored["M"] == tip and set(stored) == {"time", "M", "result_ids"}
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]

def test_slow_zone_keeps_only_store_references(case):
    ports, team = case

    def slow(inputs):
        ports.clock.sleep(901)
        return True

    ports.jin = FakeJin(ports.clock, {"tests::slow": Check((), slow)})
    assert not proof.gate(ports, team, team.repo, level="zit", timing=("G4", "commit", "app"))["exit"]
    (entry,) = json.loads(ports.files.read_text(team.dir / "slow-tests.json"))
    assert entry["zone"] == "app" and entry["result_ids"] == ["0000000000000001"]
    assert "total_s" not in entry and entry["steps"] == [{"step": "tests::slow"}]
    row = json.loads(ports.files.read_text(team.dir / "landed.log"))
    assert set(row) == {"time", "stage", "commit", "result_ids"}
    assert team.notifications[0][0] == "Coord-app"


@pytest.mark.parametrize("recorded", [True, False])
def test_historical_proof_removes_worktree(case, recorded):
    ports, team = case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"ok"
    git.stage(repo)
    commit = git.commit(repo, "candidate")
    ports.jin.recorded = recorded
    assert proof.prove_commit(ports, team, commit)["exit"] == (0 if recorded else 3)
    ((_, tree, level, base, _, _),) = ports.jin.calls
    assert (level, base) == ("rit", commit + "^")
    assert str(tree) not in git.repositories and not ports.files.exists(tree.parent)
