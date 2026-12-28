# codechi:test zit
import contextlib
import json
from unittest.mock import Mock

import pytest

import dan.integration.queue_batch as codeteam_queue_batch
from dan.integration.queue_batch import queue_batch


# The batch's stage record names its own team; that another team's record leaves this queue unwaited is land's
# running_batch_wos, proved by its running-other-team row.
def test_queue_batch_stage_admission_team(fixture):
    f = fixture
    f.land.stage_admit = Mock(side_effect=lambda *args, **kwargs: contextlib.nullcontext())

    assert queue_batch(f.team, f.paths, f.land) is True
    f.land.stage_admit.assert_called_once()
    args, kwargs = f.land.stage_admit.call_args
    assert args == ("Stage 2", "integration step of a, a2, b")
    assert kwargs.get("team") == str(f.team.manifest)
    assert "holds" not in kwargs


@pytest.mark.parametrize("reason, recipient, tool, matched_fail, all_sent", [
    pytest.param("zit_skip is not configured", "Coord-B", None, False, False, id="zit-skip-owner"),
    pytest.param("ccjin prove refused: no check", "creator", "Jin", False, False, id="jin-owner"),
    pytest.param("missing team configuration", "creator", None, False, False, id="team-setup-owner"),
    pytest.param("ccdan refused: missing setup", "creator", None, False, False, id="dan-owner"),
    pytest.param("zit_skip is not configured", "Coord-B", None, True, False, id="refused-beside-matched-fail"),
    pytest.param("zit_skip is not configured", "Coord-B", None, True, True, id="every-entry-sent-back"),
])
def test_refused_step_holds_queue_batch(fixture, reason, recipient, tool, matched_fail, all_sent):
    f = fixture
    other = f.paths[0].parent / "03.json"
    f.land.files.write_text(other, json.dumps({"wo": "other", "tip": "to"}))
    if all_sent:
        f.paths = [f.paths[1]]
    f.state["refused"] = reason
    if matched_fail:
        f.state["fail"] = "tb"
    assert queue_batch(f.team, f.paths, f.land) is True
    assert f.landed == []
    held_paths = [] if all_sent else f.paths[:1] if matched_fail else f.paths
    for path in held_paths:
        assert f.land.files.exists(path)
        hold = json.loads(f.land.files.read_text(path))["hold"]
        assert set(hold) == {"by", "at", "because"}
        assert hold["by"] == "queue-run"
        assert isinstance(hold["at"], str)
        assert isinstance(hold["because"], str)
        assert hold["because"].startswith("tool fault: ")
        assert "tests B" in hold["because"] and reason in hold["because"]
    assert "hold" not in json.loads(f.land.files.read_text(other))
    held_wos = [] if all_sent else ["a", "a2"] if matched_fail else ["a", "a2", "b"]
    assert all(f.records[wo]["queued"] == "now" for wo in held_wos)
    notices = [call.args for call in f.team.notify.call_args_list]
    notes = [notice for notice in notices if notice[1] == "NOTE"]
    assert len(notes) == 1
    assert notes[0][0] == recipient
    text = notes[0][2]
    assert reason in text
    assert all(wo in text for wo in held_wos)
    if all_sent:
        assert "land-hold" not in text
    else:
        heads = ["a"] if matched_fail else ["a", "b"]
        lines = text.splitlines()
        release_lines = [[line for line in lines if f"land-hold {wo} --release" in line] for wo in heads]
        assert all(release_lines)
        assert len({matching[0] for matching in release_lines}) == len(heads)
    if tool:
        assert tool in text
    requests = [notice for notice in notices if notice[1] == "REQUEST"]
    if matched_fail:
        assert len(requests) == 1 and requests[0][:2] == ("Coord-B", "REQUEST")
        assert not f.land.files.exists(f.paths[-1])
        assert "queued" not in f.records["b"]
        f.land.batch_callees.assert_called_once()
    else:
        assert requests == []
        f.land.batch_callees.assert_not_called()
    held_events = [call.args[0] for call in f.team.log.call_args_list
                   if call.args[0].get("result") == "integration held"]
    if all_sent:
        assert held_events == []
    else:
        assert len(held_events) == 1
        assert held_events[0]["wos"] == held_wos


def test_whole_batch_passes_and_saves_rows_before_landing_in_order(fixture):
    f = fixture
    f.records["a"]["stage2_tests_s"] = 1200.0
    f.records["a2"]["stage2_tests_s"] = 400.0
    assert queue_batch(f.team, f.paths, f.land) is True
    assert len(f.land.step_results.call_args_list) == 2
    assert all(call.kwargs.get("team") is f.team for call in f.land.step_results.call_args_list)
    assert [name for name, _ in f.landed] == ["a", "b"]
    assert f.runs == [("integ+ta+ta2+tb", {"A", "B"}, {"src/a", "src/b", "shared"})]
    saved_before_first_land = {row["wo"]: row for row in f.landed[0][1]}
    for wo in ("a", "a2", "b"):
        assert saved_before_first_land[wo]["stage2"] == [
            {"step": "compile A", "result": "pass", "seconds": 1, "group": "compile", "kept": "batch-integ+ta+t"},
            {"step": "tests A", "result": "pass", "seconds": 1, "group": "integration", "kept": "batch-integ+ta+t"}]
    assert {wo: saved_before_first_land[wo].get("stage2_tests_s") for wo in ("a", "a2", "b")} == {
        "a": 1200.0, "a2": 1000.0, "b": 1000.0}
    f.land.keep_recheck_logs.assert_called_once()


def test_entry_after_the_sent_back_one_still_lands(fixture):
    f = fixture
    path_c = f.paths[0].parent / "03.json"
    f.land.files.write_text(path_c, json.dumps({"wo": "c", "tip": "tc", "base": "base", "zones": ["C"],
                                  "files": ["src/c.py"], "review": "land", "integration": "owed"}))
    f.paths.append(path_c)
    f.records["c"] = {"wo": "c", "zone": "C", "queued": "now", "stage2": []}
    f.state["fail"] = "tb"
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a", "c"]
    assert "queued" not in f.records["b"]


def test_unmatched_batch_failure_lands_every_entry_and_opens_finding(fixture):
    f = fixture
    f.state["fail"] = "tb"
    original_out = f.land.out.side_effect
    f.land.out.side_effect = lambda repo, *args: ('' if args[:2] == ("diff", "-U0")
                                                 else original_out(repo, *args))
    f.land.FindingsLock = lambda team: contextlib.nullcontext()
    f.land.all_findings = Mock(return_value=[])
    f.land.landed_rec = lambda team, wo: f.records[wo]
    f.land.feature_of = lambda rec: "feature"
    findings = []
    f.land.load_findings = lambda team, feature: findings
    f.land.save_findings = Mock()
    f.land.is_test_step = lambda name: name.startswith("tests ")
    f.land.step_owner = lambda team, name: "A"
    f.land.integration_send_back.side_effect = lambda wos, integration, commit, rows, frames=None: str(frames)
    assert queue_batch(f.team, f.paths, f.land) is True
    assert len(f.runs) == 1
    assert [name for name, _ in f.landed] == ["a", "b"]
    assert len(findings) == 1
    assert findings[0]["test"] == "tests A"
    assert findings[0]["wos"] == ["a", "a2", "b"]
    assert "FIX-FORWARD" in f.team.notify.call_args.args[2]


def test_matched_entry_is_sent_back_with_batch_results_and_other_entry_lands(fixture):
    f = fixture
    f.state["fail"] = "tb"
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a"]
    assert not f.land.files.exists(f.paths[1])
    assert "queued" not in f.records["b"]
    assert f.records["b"]["stage2"][-1]["result"] == "fail"
    f.team.notify.assert_called_once()
    recipient, kind, text = f.team.notify.call_args.args
    assert (recipient, kind) == ("Coord-B", "REQUEST")
    assert all(s in text for s in ("b", "tests A", "test_failure", "/logs/failure.log"))
    assert f.team.log.call_args.args[0]["result"] == "integration failed"
    assert [commit for commit, _, _ in f.runs] == ["integ+ta+ta2+tb"]
    assert f.records["b"]["stage2"][-1]["kept"] == "batch-integ+ta+t"
    assert "src/b.py" in text
    assert f.land.integration_send_back.call_args.args[1] == "integration"
    assert "integration" in text
    f.land.report_slow_tests.assert_called_once()
    args = f.land.report_slow_tests.call_args.args
    assert args[0] is f.team and args[1] == {"total_s": 901}
    assert args[3] == "combined integration"
    assert args[4] == {"wo": "a", "zone": "A", "stage": 2, "commit": "integ+ta+ta2+tb"}
    assert set(args[5]) == {"src/a", "src/b", "shared"}


@pytest.mark.parametrize("incomplete", [["test_failure"], []], ids=["incomplete", "complete"])
def test_failing_step_callee_results(fixture, monkeypatch, tmp_path, incomplete):
    f = fixture
    f.state["fail"] = "tb"
    # Only existing files inside the checkout count, once per resolved path and line.
    f.state["text"] += f"\n{f.paths[0]}:2\nmissing.py:3\n./src/b.py:7\n{tmp_path}/itest/src/b.py:5"
    monkeypatch.setattr(f.land, "batch_callees",
                        Mock(return_value=[[["src/b.py", None]], incomplete]))
    verdict = Mock(return_value=True)
    monkeypatch.setattr(codeteam_queue_batch, "batch_verdict", verdict)
    assert queue_batch(f.team, f.paths, f.land) is True
    result = verdict.call_args.args[3]["results"][1]
    assert result["frames"] == [["src/b.py", 7], ["src/b.py", 5], ["src/b.py", None]]
    if incomplete:
        assert result["callees_incomplete"] == ["test_failure"]
    else:
        assert "callees_incomplete" not in result


@pytest.mark.parametrize("wo, files, landed, run, index, members, causes", [
    ("a2", ["bad.py"], ["b"], ("integ+tb", {"B"}, {"shared", "src/b"}), 0, ["a", "a2"], ["prior"]),
    ("b", ["shared"], ["a"], ("integ+ta+ta2", {"A"}, {"src/a", "shared"}), 1, ["b"], ["prior", "a", "a2"]),
], ids=["member-conflict-sends-entry-back", "later-entry-cites-earlier-batch-entries"])
def test_conflicting_entry_goes_back_and_the_rest_is_tested_and_landed(fixture, wo, files, landed, run, index,
                                                                       members, causes):
    f = fixture
    f.state["conflict"] = (wo, files)
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == landed
    assert f.runs == [run]
    f.land.conflicting_landings.assert_called_once_with(f.team, "base", "integ", files)
    f.land.landing_conflict.assert_called_once()
    args = f.land.landing_conflict.call_args.args
    assert args[0:2] == (f.team, f.paths[index])
    assert [r["wo"] for r in args[2]] == members
    assert args[3:] == (files, wo, causes)


@pytest.mark.parametrize("code, expected, landed, path_count", [
    (2, True, ["b"], 2), (5, False, [], 1),
], ids=["conflict-continues", "refusal-stops"])
def test_landing_result(fixture, code, expected, landed, path_count):
    f = fixture
    original = f.land.land_entry.side_effect
    f.land.land_entry.side_effect = lambda team, path: code if path == f.paths[0] else original(team, path)
    assert queue_batch(f.team, f.paths, f.land) is expected
    assert [name for name, _ in f.landed] == landed
    assert [call.args[1] for call in f.land.land_entry.call_args_list] == f.paths[:path_count]


@pytest.mark.parametrize("first, second", [
    (["A", "C", "D", "E", "F"], ["B"]),
], ids=["nonmatching-first"])
def test_slow_report_selects_matching_source(fixture, first, second):
    f = fixture
    for path, zones in zip(f.paths, (first, second)):
        entry = json.loads(f.land.files.read_text(path))
        entry["zones"] = zones
        f.land.files.write_text(path, json.dumps(entry))
    f.land.slow_tests_flag.return_value = {"total_s": 1200, "limit_s": 900, "steps": [
        {"step": "tests B (src/b)", "run_s": 800, "queued_s": 0},
        {"step": "tests A (src/a)", "run_s": 400, "queued_s": 0},
    ]}

    def owner(team, name):
        assert team is f.team
        return {"tests B (src/b)": "B", "tests A (src/a)": "A"}[name]

    f.land.step_owner = Mock(side_effect=owner)
    assert queue_batch(f.team, f.paths, f.land) is True
    f.land.report_slow_tests.assert_called_once()
    args = f.land.report_slow_tests.call_args.args
    assert args[2] == "a, a2, b"
    assert set(args[5]) == {"src/a", "src/b", "shared"}
    assert args[4] == {"wo": "b", "zone": "B", "stage": 2, "commit": "integ+ta+ta2+tb"}
    f.land.step_owner.assert_called_once_with(f.team, "tests B (src/b)")


def test_compile_failure_never_runs_integration_steps(fixture):
    f = fixture
    f.state["compile_fail"] = True
    assert queue_batch(f.team, f.paths, f.land) is True
    assert f.land.step_results.call_args_list
    assert all(call.kwargs.get("group") == "compile" for call in f.land.step_results.call_args_list)
    assert [name for name, _ in f.landed] == ["a"]
    assert not f.land.files.exists(f.paths[1])


def test_entry_held_while_its_group_ran_is_not_landed(fixture):
    f = fixture
    def hold_b(team_, commit, rows):
        entry = json.loads(f.land.files.read_text(f.paths[1]))
        f.land.files.write_text(f.paths[1], json.dumps(entry | {"hold": True}))
    f.land.keep_recheck_logs = Mock(side_effect=hold_b)
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a"]
    assert f.land.files.exists(f.paths[1])


def failing_checkout(f):
    f.land.itest_checkout = Mock(side_effect=f.land.CheckoutFailed("integ+ta+ta2+tb", "fatal: index.lock exists"))


@pytest.mark.parametrize("episode", ["first", "repeat", "recovered"], ids=["first", "repeat", "recovered"])
def test_checkout_failure_episode(fixture, episode):
    f = fixture
    working = f.land.itest_checkout
    failing_checkout(f)
    assert queue_batch(f.team, f.paths, f.land) is False
    if episode == "first":
        assert f.landed == []
        assert all(f.land.files.exists(path) for path in f.paths)
        assert all(rec["queued"] == "now" and rec["stage2"] == [] for rec in f.records.values())
        f.land.integration_send_back.assert_not_called()
        f.land.step_results.assert_not_called()
        f.land.itest_checkout.assert_called_once()
        f.team.notify.assert_called_once()
        recipient, kind, text = f.team.notify.call_args.args
        assert (recipient, kind) == ("Coord-orc", "NOTE")
        assert all(s in text for s in ("a, a2, b", "fatal: index.lock exists"))
        assert f.land.files.exists((f.team.dir / "queue-batch-checkout.json"))
    elif episode == "repeat":
        assert queue_batch(f.team, f.paths, f.land) is False
        f.team.notify.assert_called_once()
        assert f.landed == []
    else:
        f.land.itest_checkout = working
        assert queue_batch(f.team, f.paths, f.land) is True
        assert [name for name, _ in f.landed] == ["a", "b"]
        assert not f.land.files.exists((f.team.dir / "queue-batch-checkout.json"))
