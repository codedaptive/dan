"""Team gates over the two contract-tested Jin stores."""

import json
from pathlib import Path

import pytest
from dan.fakes.ccjin import Check, FakeJin, FakeReceiptJin
from dan.fakes.team import RequestTeam
from dan.landing.bisect.probes import bisect_step
from dan.landing.bisect.search import bisect_published
from dan.landing.checks import g7, proof
from dan.landing.checks.commits import drop_taken_receipts, held_receipts, hold_receipts
from dan.landing.checks.integration import ccjin_g7_steps
from dan.landing.checks.inventory import ccjin_has_checks, own_check_ids
from dan.landing.checks.receipts import (
    fresh_failed_receipts,
    g7_test_failures,
    rerun_flaky,
    status_words,
)
from dan.landing.checks.selection import ccjin_run_args, zone_test_files
from dan.landing.checks.slots import check_slot_steps
from dan.landing.folders import zit
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.publication import gate
from dan.landing.queue.units import current_units
from dan.landing.validation.validate import validate_one
from dan.model.process import Result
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


def test_request_uses_locked_zone_tip_without_groups(case):
    ports, team = case
    rec = {"tree": "/request", "wo": "R"}
    proof.request_gate(ports, team, rec, "zone-sha")
    ((verb, folder, base, env),) = ports.jin.calls
    assert (verb, folder, base) == ("prove", Path("/request"), "zone-sha")
    assert "GROUP" not in env and "CODETEAM_TEST_GROUP" not in env
    assert rec == {"tree": "/request", "wo": "R", "result_ids": ["0000000000000001"]}


@pytest.mark.parametrize("count,code", [(2, 0), (3, 5)])
def test_only_one_continuation(case, count, code, capsys):
    ports, team = case
    ports.jin = FakeJin(ports.clock, {str(i): Check((), bool) for i in range(count)}, batch_size=1)
    ports.jin.files["src"] = "ok"
    answer = proof.gate(ports, team, team.repo, base="zone")
    assert answer["exit"] == code
    first, last = ports.jin.calls
    assert first == last
    assert ("Work remains in" in capsys.readouterr().err) == bool(code)


@pytest.mark.parametrize("recorded,exit_code", [(True, 1), (False, 3)])
def test_refused_request_stays_in_its_folder(case, recorded, exit_code, capsys):
    ports, team = case
    ports.jin.recorded = recorded
    ports.jin.files["src"] = "bad"
    with pytest.raises(SystemExit) as stop:
        proof.request_gate(ports, team, {"tree": "/request", "wo": "R"}, "tip")
    assert stop.value.code == exit_code and len(ports.jin.calls) == 1
    assert set(team.wo("R")) == {"wo", "tree", "result_ids"}
    if not recorded:
        assert "prove --record" in capsys.readouterr().err


def test_unknown_commit_goes_to_creator(case):
    ports, team = case
    with pytest.raises(SystemExit):
        proof.proven(ports, team, team.repo, "gone")
    assert team.notifications[0][:2] == ("creator", "NOTE")
    assert not ports.jin.results


def test_g4_never_accepts_fresh_or_writes_receipts(case):
    ports, team = case
    ok, row = zit._run(ports, team, team.repo, "app", "commit", None, True)
    assert ok and row == {"commit": "commit", "result_ids": ["0000000000000001"]}
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, None)]


def test_g4_log_carries_ids_only(case):
    ports, team = case
    zit._carry(ports, team, team.repo, "app", {"commit": "C", "result_ids": ["id"]}, True)
    assert set(json.loads(ports.files.read_text(team.dir / "landed.log"))) == {"time", "zit", "commit", "result_ids"}


def test_g7_saves_only_the_tested_tip_and_ids(case, monkeypatch):
    ports, team = case
    tip = ports.jin.commit(team.repo)
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    path = team.dir / LANDING_FILE
    team.save_record(path, {"time": "t", "position": tip, "g7": [{"step": "legacy"}]})
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    assert stop.value.code == 0
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.root / INTEGRATION_FOLDER, None)]
    row = json.loads(ports.files.read_text(path))
    assert set(row) == {"time", "position", "g7_started", "g7_tested", "result_ids"}
    assert row["g7_tested"] == tip and row["result_ids"]


@pytest.mark.parametrize("comments", [True, False])
def test_publication_requires_live_proof(case, comments, monkeypatch):
    ports, team = case
    tip = ports.jin.commit(team.repo)
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    rec = {"change_id": "A", "commit": "squash", "zone": "app"}
    if not comments:
        assert gate.prove_tip(ports, team, team.repo, rec)
        ports.jin.disputed.update(rec["result_ids"])
    else:
        ports.jin.files["src"] = "bad"
    with pytest.raises(SystemExit) as stop:
        gate.publish(
            ports, team, rec, team.repo, "base", recheck=True, passed=True, comments=comments, no_new_failure=False
        )
    assert stop.value.code == 3
    assert [call[0] for call in ports.jin.calls] == (["prove"] if comments else ["prove", "proven"])
    if not comments:
        assert ports.jin.calls[-1][2] == tip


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


def test_bisection_reads_one_candidate_without_confirmation(case):
    ports, team = case
    first = ports.jin.commit(team.repo)
    ports.jin.files["src"] = "bad"
    bad = ports.jin.commit(team.repo)
    ports.jin.prove(team.repo)
    ports.jin.calls.clear()
    assert bisect_published(ports, team, {}, first, [bad, "last"], {"suite"}) == (bad, None)
    assert [call[:3] for call in ports.jin.calls] == [("proven", team.repo, bad)]
    assert not ports.files.exists(team.dir / "v55-bisect.jsonl")


def test_missing_proof_stops_bisection(case):
    ports, team = case
    tip = ports.jin.commit(team.repo)
    assert bisect_step(ports, team, {}, "A", "B", tip, {"suite"}) == (None, None)
    assert not ports.jin.results and not ports.files.exists(team.dir / "v55-bisect.jsonl")


def test_validation_never_runs_an_unproven_commit(case):
    ports, team = case
    tip = ports.jin.commit(team.repo)
    assert validate_one(ports, team, {"local": False}, tip)["result"] == "unproven"
    assert set(json.loads(ports.files.read_text(team.dir / "validation-results.jsonl"))) == {
        "time",
        "commit",
        "result_ids",
        "v54",
    }
    assert [call[:3] for call in ports.jin.calls] == [("proven", team.repo, tip)]


def test_unit_evidence_uses_the_head_snapshot(case):
    ports, team = case
    ports.jin.commit(team.repo)
    assert not current_units(team, team.repo, "app", ports=ports)
    ports.jin.prove(team.repo)
    ports.jin.files.clear()
    assert current_units(team, team.repo, "app", ports=ports)


@pytest.fixture
def legacy(case):
    ports, team = case
    team.m["land"] = {"root_files": ["jin.toml"]}
    ports.receipts = FakeReceiptJin(ports.clock, {"api": Check(("src",), bool, level="integration")})
    return ports, team


def test_level_selection_for_deleted_inputs(legacy):
    ports, team = legacy
    steps, empty = ccjin_g7_steps(ports, team, team.repo, ["app"], ["src/deleted"])
    assert steps == [("ccjin integration (app)", "ccjin run --level integration api")] and not empty
    assert not ports.jin.calls


def test_empty_level_has_no_checks(legacy):
    ports, team = legacy
    assert ccjin_has_checks(ports, "ccjin", "zone", None, team.repo, {}) is False


def test_fresh_only_repeats_failed_receipts(legacy):
    ports, team = legacy
    jin = ports.receipts
    jin.run_checks(team.repo)
    fresh_failed_receipts(ports, team, team.repo, [("api", "ccjin run api")])
    assert ["run", "--fresh", "api"] in jin.calls
    assert len(jin.results) == 2 and not ports.jin.calls


def test_held_receipts_survive_until_taken(legacy):
    ports, team = legacy
    values = {"a": b"\xff", "b": None}
    hold_receipts(ports, team, values)
    drop_taken_receipts(ports, team, {})
    assert held_receipts(ports, team) == values
    drop_taken_receipts(ports, team, {"g7_receipts": {"held": True}})
    assert not held_receipts(ports, team)


def test_own_checks_skip_nested_and_dot_folders(legacy):
    ports, team = legacy
    for name in ("src", "src/.build", "src/partner"):
        ports.files.ensure_folder(team.repo / name)
        ports.files.write_text(team.repo / name / "jin.toml", f'[[check]]\nid="{name}"\nlevel="unit"')
    assert own_check_ids(ports, team.repo, "src", ["src/partner"], "unit") == ["src"]


def test_status_words_keep_quoted_ids():
    assert status_words("( export GROUP=integration; ccjin run 'a b'\n)") == ["ccjin", "status", "a b", "--json"]
    assert status_words("ccjin run '") is None


@pytest.mark.parametrize("move", [False, True])
def test_proven_tip_is_published_under_approval_lock(case, monkeypatch, move):
    ports, team = case
    tip = ports.jin.commit(team.repo)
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

    def attempt():
        return gate.publish(
            ports, team, rec, team.repo, "base", recheck=True, passed=False, comments=True, no_new_failure=False
        )

    if move:
        with pytest.raises(SystemExit) as stop:
            attempt()
        assert stop.value.code == 3 and not published
    else:
        assert attempt() == ([], None, tip)
        assert published == [(team.repo, "main", "integration", "base")]
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, None), ("proven", team.repo, tip)]
    token = ports.files.lock(team.dir / "approvals.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_legacy_g7_marker_cannot_authorize_switched_publish(case, monkeypatch):
    ports, team = case
    tip = ports.jin.commit(team.repo)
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
    tip = ports.jin.commit(team.repo)
    monkeypatch.setattr(results, "out", lambda *_: tip)
    if passed:
        assert results.recheck_steps(team, team.repo, (), ports=ports) == ([], [])
    else:
        with pytest.raises(SystemExit) as stop:
            results.recheck_steps(team, team.repo, (), ports=ports)
        assert stop.value.code == 3
    stored = json.loads(ports.files.read_text(team.dir / "integration-results.jsonl"))
    assert stored["M"] == tip and set(stored) == {"time", "M", "result_ids"}
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, None)]


@pytest.mark.parametrize("exists,passing,accepted", [(True, True, False), (False, False, False), (False, True, True)])
def test_only_removed_receipts_cross_on_proven_head(case, monkeypatch, exists, passing, accepted):
    from dan.landing.queue import walls

    ports, team = case
    if not passing:
        ports.jin.files["src"] = "bad"
    ports.jin.prove(team.repo)
    ports.jin.commit(team.repo)
    ports.jin.calls.clear()
    path = "validation/jin/app/1234567890abcdef.json"
    files = [path, ".jin/anything", "validation/jin/app/bad.json"]
    if exists:
        ports.files.ensure_folder((team.repo / path).parent)
        ports.files.write_text(team.repo / path, "{}")
    monkeypatch.setattr(walls, "outside_walls", lambda *args, **kwargs: files)
    monkeypatch.setattr(walls, "guard_walls", lambda *_: None)
    rec = {"zone": "app", "tree": str(team.repo)}
    assert walls.g1_outside_walls(team, rec, files, ports=ports) == (files[1:] if accepted else files)
    assert [call[:3] for call in ports.jin.calls] == ([] if exists else [("proven", team.repo, "HEAD")])


def test_join_proves_each_moved_tree_before_join(case, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    from dan.landing.folders import join

    ports, team = case
    rec = {"wo": "R", "zone": "app", "bookmark": "zone/app", "tree": str(team.repo)}
    tips = {"zone/app": "base", "HEAD": "request"}
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.join_base = lambda base: {}
    ports.not_joined = lambda *_: False
    monkeypatch.setattr(join, "_join_view", lambda *_: ([], ["app"], None))
    monkeypatch.setattr(join, "git", lambda p, tree, op, ref: SimpleNamespace(stdout=tips[ref]))
    monkeypatch.setattr(join, "carry_tool_check", lambda *_: True)

    def move(*args, **kwargs):
        assert ports.jin.calls[-1][:3] == ("prove", team.repo, tips["zone/app"])
        if tips["zone/app"] == "base":
            tips["zone/app"] = "next"
            return SimpleNamespace(status="moved", conflicts={})
        return SimpleNamespace(status="joined", conflicts={})

    ports.history.join = move
    assert join._join_under_locks(ports, team, rec, {}).status == "joined"
    assert [call[2] for call in ports.jin.calls] == ["base", "next"]
    assert rec["rebases"] == 1


def test_jin_one_step_uses_streaming_port(legacy):
    from dan.landing.landing.steps import step_results

    ports, team = legacy
    ports.receipts = FakeReceiptJin(ports.clock, {"a b": Check((), bool)}, proc=ports.proc)
    ports.receipts.files["src"] = "ok"
    command = "( export GROUP=integration CODETEAM_TEST_GROUP=integration; ccjin run 'a b'\n)"
    (result,) = step_results(ports, team.repo, [("api", command)], {"GROUP": "integration"})
    assert result["outcome"] == "PASS" and ports.receipts.calls == [["run", "a b"]]
    assert not ports.jin.calls


def test_slow_zone_keeps_only_store_references(case):
    ports, team = case

    def slow(inputs):
        ports.clock.sleep(901)
        return True

    ports.jin = FakeJin(ports.clock, {"tests::slow": Check((), slow)})
    assert not proof.gate(ports, team, team.repo, timing=("G4", "commit", "app"))["exit"]
    (entry,) = json.loads(ports.files.read_text(team.dir / "slow-tests.json"))
    assert entry["zone"] == "app" and entry["result_ids"] == ["0000000000000001"]
    assert "total_s" not in entry and entry["steps"] == [{"step": "tests::slow"}]
    row = json.loads(ports.files.read_text(team.dir / "landed.log"))
    assert set(row) == {"time", "stage", "commit", "result_ids"}
    assert team.notifications[0][0] == "Coord-app"


@pytest.mark.parametrize(
    "manifest,expected",
    [
        (
            {"orchestrator_jin_checks": {"zone": ["tests-integration", "root-zone"]}},
            ["run", "tests-integration", "root-zone"],
        ),
        ({}, ["run"]),
    ],
    ids=["orc-zone-ids", "no-orc-ids"],
)
def test_orc_zone_check_selection(legacy, manifest, expected):
    _, team = legacy
    team.m.update(manifest)
    assert ccjin_run_args(team, "orc", "zone") == expected


@pytest.mark.parametrize(
    "path,nested,files,expected",
    [
        (
            "app",
            ["app/sub"],
            {
                "app/jin.toml": '[[check]]\nid="first"\nlevel="zone"\n[[check]]\nid="second"\nlevel="zone"\n',
                "app/sub/jin.toml": '[[check]]\nid="nested"\nlevel="zone"\n',
                "app/z/jin.toml": '[[check]]\nid="last"\nlevel="zone"\n',
            },
            ["first", "second", "last"],
        ),
        (
            ".",
            ["app", "lib"],
            {
                "jin.toml": '[[check]]\nid="root"\nlevel="zone"\n',
                "other/jin.toml": '[[check]]\nid="other"\nlevel="zone"\n',
                "app/jin.toml": '[[check]]\nid="app"\nlevel="zone"\n',
                "lib/jin.toml": '[[check]]\nid="lib"\nlevel="zone"\n',
            },
            ["root", "other"],
        ),
        (
            "app",
            [],
            {
                "app/jin.toml": '[[check]]\nid="unit"\nlevel="unit"\n[[check]]\nid="zone"\nlevel="zone"\n'
                '[[check]]\nid="integration"\nlevel="integration"\n[[check]]\nid="unlevelled"\n'
            },
            ["zone"],
        ),
        ("app", [], {"app/bad/jin.toml": "[[check]\n"}, None),
        ("app", [], {"app/bad/jin.toml": '[[check]]\nlevel="zone"\n'}, None),
        ("app", [], {"app/bad/jin.toml": '[check]\nid="one"\nlevel="zone"\n'}, None),
    ],
    ids=["nested", "root", "level", "invalid-toml", "no-id", "single-table"],
)
def test_own_check_ids(legacy, path, nested, files, expected):
    ports, team = legacy
    for name, content in files.items():
        ports.files.ensure_folder((team.repo / name).parent)
        ports.files.write_text(team.repo / name, content)
    if expected is None:
        with pytest.raises(ValueError, match="app/bad/jin.toml"):
            own_check_ids(ports, team.repo, path, nested, "zone")
    else:
        assert own_check_ids(ports, team.repo, path, nested, "zone") == expected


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
                    {"name": "app", "path": ".", "owns": ["src/app", "tests/app"], "jin_checks": {"zone": ["app-zone"]}}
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
def test_zone_test_files(legacy, manifest, zones, zone, globs, files, expected):
    ports, team = legacy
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
def test_check_slot_expands_only_configured_command(legacy, target, command, expected):
    ports, team = legacy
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


def test_partial_g7_cannot_authorize_either_verdict(case, monkeypatch):
    ports, team = case
    ports.jin = FakeJin(ports.clock, {str(i): Check((), bool) for i in range(3)}, batch_size=1)
    ports.jin.files["src"] = "ok"
    tip = ports.jin.commit(team.repo)
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    path = team.dir / LANDING_FILE
    team.save_record(
        path,
        {
            "time": "t",
            "position": tip,
            "g7_tested": tip,
            "g7_placeless": ["old"],
            "result_ids": ["old"],
            "batch": [{"change_id": "A", "g6": {}}, {"change_id": "B", "g8": {}}],
        },
    )
    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)
    assert stop.value.code == 3
    row = json.loads(ports.files.read_text(path))
    assert row["batch"] == [{"change_id": "A"}, {"change_id": "B"}]
    assert row["result_ids"] == [] and "g7_tested" not in row and "g7_placeless" not in row
    assert [call[0] for call in ports.jin.calls] == ["prove", "prove"]


def test_failed_g7_keeps_ids_without_a_passing_marker(case, monkeypatch):
    ports, team = case
    ports.jin.files["src"] = "bad"
    tip = ports.jin.commit(team.repo)
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    rec = {"g7_tested": tip}
    assert not gate.prove_tip(ports, team, team.repo, rec)
    assert rec == {"result_ids": ["0000000000000001"]}


def test_unrelated_failure_is_not_the_bisect_target(case):
    ports, team = case
    ports.jin.files["src"] = "bad"
    tip = ports.jin.commit(team.repo)
    ports.jin.prove(team.repo)
    ports.jin.calls.clear()
    assert bisect_step(ports, team, {}, "A", "B", tip, {"other"}) == (False, None)
    assert [call[:3] for call in ports.jin.calls] == [("proven", team.repo, tip)]


def test_validation_suite_uses_folder_proof(case):
    from dan.landing.review.validation import cmd_validate_suite

    ports, team = case
    ports.cwd = lambda: team.repo
    with pytest.raises(SystemExit) as stop:
        cmd_validate_suite(team, None, ports=ports)
    assert stop.value.code == 0
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, None)]


def test_recheck_routes_live_failures_without_a_run_log(case):
    from dan.landing.recheck.results import recheck_result

    ports, team = case
    ports.jin.files["src"] = "bad"
    row = {"M": ports.jin.commit(team.repo), "wo": "w", "zones": ["app"], "overlapping": False}
    result = recheck_result(team, team.repo, row, ports=ports)
    assert result["tests"] == [{"name": "suite", "result": "fail", "result_id": result["result_ids"][0]}]
    assert not ports.files.exists(team.dir / "recheck-logs")
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, None)]


@pytest.mark.parametrize("selectors", ["api", "--level integration api"])
@pytest.mark.parametrize(
    "verdict, counted, force, refresh",
    [
        ("failed", False, False, True),
        ("broken", False, False, True),
        ("flaky", False, False, True),
        ("flaky", True, False, False),
        ("proven", False, False, False),
        ("failed", False, True, True),
        ("broken", False, True, True),
        ("flaky", False, True, True),
        ("flaky", True, True, True),
        ("proven", False, True, False),
        (None, False, True, True),
    ],
)
def test_refresh_policy(legacy, selectors, verdict, counted, force, refresh):
    ports, team = legacy
    jin = ports.receipts
    jin.declared["api"] = Check(("src",), bool, level="integration", flaky_ok=counted)
    jin.run_checks(team.repo)
    jin.results[jin.latest["api"]]["verdict"] = verdict
    if verdict is None:
        jin.capture_error = Result(2, b"invalid status")
    command = f"/opt/bin/ccjin run {selectors}"
    if selectors != "api":
        command = f"( export GROUP=integration CODETEAM_TEST_GROUP=integration; {command}\n)"
    fresh_failed_receipts(ports, team, team.repo, [("step", command)], not_proven=force)
    runs = [words for words in jin.calls if words[0] == "run"]
    args = selectors.split() if verdict is None else ["api"]
    assert runs == ([["run", "--fresh", *args]] if refresh else [])


def test_flaky_g7_gets_one_fresh_attempt(legacy):
    ports, team = legacy
    jin = ports.receipts
    jin.files["src"] = "good"
    jin.run_checks(team.repo)
    jin.results[jin.latest["api"]]["verdict"] = "flaky"
    results = rerun_flaky(ports, team, team.repo, [("step", "ccjin run api")], [{"outcome": "FAIL"}])
    assert results == [{"outcome": "PASS"}]
    assert [words for words in jin.calls if words[0] == "run"] == [["run", "--fresh", "api"]]


@pytest.mark.parametrize("mode", ["named", "broken", "other", "invalid", "proven"])
def test_g7_failure_names_come_only_from_status(legacy, mode):
    ports, team = legacy
    jin = ports.receipts
    jin.run_checks(team.repo)
    row = jin.results[jin.latest["api"]]
    names = ["a.py::one", "a.py::two"] if mode == "named" else []
    row["failures"] = [{"name": name} for name in names]
    if mode in ("broken", "proven"):
        row["verdict"] = mode
    if mode == "invalid":
        jin.capture_error = Result(1, b"invalid status")
    command = (
        "make test"
        if mode == "other"
        else "( export GROUP=integration; /opt/bin/ccjin run --level integration api 'cmd pytest'\n)"
    )
    check = "api" if mode in ("named", "broken") else None
    assert g7_test_failures(ports, team, team.repo, "s", command) == [{"step": "s", "check": check, "tests": names}]
    assert jin.calls == (
        [] if mode == "other" else [["status", "--level", "integration", "api", "cmd pytest", "--json"]]
    )
