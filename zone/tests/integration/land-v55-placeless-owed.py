"""G7 off-path routing and placeless filing."""
import importlib
import os
from unittest.mock import Mock

import pytest

support = importlib.import_module("land-v55-placeless-setup")
cl, setup, real, resets, owed_failures = (support.cl, support.setup, support.real, support.resets, support.owed_failures)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("kind, refusal", [("single", "sent-back"), ("single", "base-moved"), ("batch", "base-moved"),
                                           ("batch", "all-left")],
                         ids=["landing-sent-back", "landing-base-moved", "batch-base-moved", "batch-all-left"])
def test_refusal_keeps_placeless_when_filing_raises(real, monkeypatch, capsys, kind, refusal):
    team, batch = real
    rec = batch if kind == "batch" else {**batch["batch"][0], "base": "BASE", "time": "now"}
    rec["g7_placeless"] = ["p1", "p2"]
    cl.g7_fix_forward.side_effect = RuntimeError("filing failed")
    left = {"sent-back": [rec], "all-left": batch["batch"]}.get(refusal, [])
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=left))
    if refusal == "base-moved":
        cl.codeteam_jj.publish.side_effect = cl.codeteam_jj.PublishRefused("main", "BASE", "MOVED")
    with pytest.raises(SystemExit) as exit_:
        if kind == "batch":
            cl.publish_batch(team, rec, team.dir, team.dir)
        else:
            cl.publish_landing(team, "A", rec, team.dir, team.dir)
    assert exit_.value.code == 3
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 2
    assert errors[0].startswith("placeless G7 failures not filed:") and "filing failed" in errors[0]
    assert errors[1].startswith("publish refused:")
    assert owed_failures(team) == [["p1", "p2"]]


def test_note_raise_after_unlink_keeps_placeless_owed(real, monkeypatch):
    team, batch = real
    rec = {**batch["batch"][0], "base": "BASE", "time": "now", "g7_placeless": ["p1"]}
    cl.save_record(team.dir / cl.LANDING_FILE, rec)
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))
    monkeypatch.setattr(cl, "reach", Mock(return_value=["lib"]))
    team.notify = Mock(side_effect=RuntimeError("notify down"))
    with pytest.raises(RuntimeError, match="notify down"):
        cl.publish_landing(team, "A", rec, team.dir, team.dir)
    assert not (team.dir / cl.LANDING_FILE).exists()
    assert owed_failures(team) == [["p1"]]


def test_owed_after_crash_files_each_once(real):
    team, batch = real
    landing = {**batch["batch"][0], "base": "BASE", "time": "now"}
    cl.save_record(team.dir / cl.OWED_FILE, [{"landing": landing, "failures": ["p1", "p2"]}])
    rec = {**landing, "g7_placeless": ["p1", "p2"]}
    cl.save_record(team.dir / cl.LANDING_FILE, rec)
    cl.off_path_fix_forward(team, rec, [])
    assert [(call.args[2], call.args[3]) for call in cl.g7_fix_forward.call_args_list] == [(None, "p1"), (None, "p2")]


@pytest.mark.parametrize("path, fresh", [
    ("fail_batch-reland-raises", []), ("without-reland-raises", []),
    ("fail_batch-fresh-reland-raises", ["p2"]), ("fail_landing-fresh-drop-raises", ["p2"]),
])
def test_reset_owes_carried_placeless(resets, monkeypatch, path, fresh):
    team, batch, single, waiting = resets
    rec = waiting(single if path.startswith("fail_landing") else batch, ["p1"])
    monkeypatch.setattr(cl, "land_batch", Mock(side_effect=RuntimeError("land down")))
    monkeypatch.setattr(cl, "drop_approval", Mock(side_effect=RuntimeError("land down")) if path.startswith(
        "fail_landing") else Mock())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[batch["batch"][0]]))
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(["app/a.py:3 bad"], fresh)))
    monkeypatch.setattr(cl, "failing_members", Mock(return_value=({"A": ["app/a.py:3 bad"]}, [])))
    with pytest.raises(RuntimeError, match="land down"):
        if path.startswith("fail_landing"):
            cl.fail_landing(team, rec, team.dir, ["app/a.py:3 bad", *fresh], team.dir)
        elif path.startswith("fail_batch"):
            cl.fail_batch(team, rec, team.dir, ["app/a.py:3 bad", *fresh], team.dir)
        else:
            cl.publish_batch(team, rec, team.dir, team.dir)
    assert owed_failures(team) == [["p1", *fresh]]


@pytest.mark.parametrize("path", ["fail_landing-owned", "fail_batch-no-rest", "fail_batch-fresh-no-rest"])
def test_send_back_catches_filing_and_keeps_owed(resets, monkeypatch, capsys, path):
    team, batch, single, waiting = resets
    cl.g7_fix_forward.side_effect = RuntimeError("filing failed")
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(["app/a.py:3 bad"], [])))
    owned = {"A": ["app/a.py:3 bad"], "B": ["lib/b.py:9 bad"], "C": ["web/c.py:7 bad"]}
    monkeypatch.setattr(cl, "failing_members", Mock(return_value=(owned, [])))
    if path == "fail_landing-owned":
        cl.fail_landing(team, waiting(single, ["p1"]), team.dir, ["app/a.py:3 bad"], team.dir)
    elif path == "fail_batch-fresh-no-rest":
        monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(["app/a.py:3 bad"], ["p1", "p2"])))
        cl.fail_batch(team, waiting(batch, []), team.dir, ["app/a.py:3 bad", "p1", "p2"], team.dir)
    else:
        cl.fail_batch(team, waiting(batch, ["p1"]), team.dir, ["app/a.py:3 bad"], team.dir)
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 1 and errors[0].startswith("placeless G7 failures not filed:")
    assert owed_failures(team) == ([["p1", "p2"]] if path == "fail_batch-fresh-no-rest" else [["p1"]])


def test_off_path_fix_forward_keeps_unfiled_and_replays(real):
    team, rec = real
    failures = ["first.py:1 bad", "second.py:2 bad", "p1"]
    cl.g7_fix_forward.side_effect = [None, RuntimeError("filing failed")]
    with pytest.raises(RuntimeError, match="filing failed"):
        cl.off_path_fix_forward(team, rec, failures)
    assert owed_failures(team) == [["second.py:2 bad", "p1"]]
    cl.g7_fix_forward.reset_mock(side_effect=True)
    cl.off_path_fix_forward(team, {"change_id": "other", "zone": "other"}, [])
    assert [(c.args[1], c.args[2], c.args[3]) for c in cl.g7_fix_forward.call_args_list] == [
        (rec, "second.py:2", "second.py:2 bad"), (rec, None, "p1")]
    assert not (team.dir / cl.OWED_FILE).exists()


@pytest.mark.parametrize("route,raises", [
    ("single-send-back", False), ("single-send-back", True),
    ("batch-hold", False), ("batch-hold", True),
    ("batch-clears", False),
    ("single-publish", False), ("single-publish", True),
    ("batch-publish", False), ("batch-publish", True),
    ("same-tree", False), ("same-tree", True),
    ("nothing-lands", False), ("different-tree", False),
])
def test_off_path_failure_routes_fresh(real, monkeypatch, capsys, route, raises):
    team, batch = real
    team.repo, team.manifest = team.dir, team.dir / "team.toml"
    rec = {**batch["batch"][0], "base": "BASE", "time": "now"} if route.startswith("single") else batch
    entry = {"step": "unit", "check": None, "tests": ["t1"]}
    rec["g7_failures"] = [entry]
    members = batch["batch"][1:] if route == "batch-clears" else batch["batch"]
    landed = {**batch, "batch": [dict(m, position=m["position"] + 10) for m in members]}
    events = []
    monkeypatch.setattr(cl, "base_run", Mock(return_value=([entry] if route in (
        "single-send-back", "batch-hold", "batch-clears") else [], route in (
        "batch-hold", "same-tree", "nothing-lands", "different-tree"))))
    monkeypatch.setattr(cl, "land_batch", Mock(return_value=(None, None) if route in (
        "batch-hold", "nothing-lands") else (team.dir, landed)))
    monkeypatch.setattr(cl, "rerun_g7_steps", Mock(return_value=[]))
    monkeypatch.setattr(cl, "wait_for_verdict", Mock())
    monkeypatch.setattr(cl, "drop_approval", Mock())
    monkeypatch.setattr(cl, "hold_squash", Mock())
    monkeypatch.setattr(cl, "recommit_g7_receipts", Mock())
    monkeypatch.setattr(cl, "out", Mock(side_effect=lambda repo, *args: (
        "different" if route == "different-tree" and "12^{tree}" in args else "same")))
    monkeypatch.setattr(cl, "publish_landing", Mock(side_effect=lambda *a, **kw: events.append("publish")))
    monkeypatch.setattr(cl, "publish_batch", Mock(side_effect=lambda *a, **kw: events.append("publish")))
    def file_failure(team, landing, where, failure):
        events.append((team, landing, where, failure))
        if raises:
            raise RuntimeError("filing failed")
    cl.g7_fix_forward.side_effect = file_failure
    cl.off_path_fix_forward(team, rec, ["p1"], owe_only=True)  # as fail_landing and fail_batch owe it first
    cl.off_path_failure(team, rec, team.dir, team.dir, "land-verdict", ["lib/b.py:9 bad"], ["p1"])
    errors = capsys.readouterr().err.splitlines()
    if raises:
        assert len(errors) == 1 and errors[0].startswith("placeless G7 failures not filed:")
        assert owed_failures(team) == ([["p1"]] if route in ("single-send-back", "batch-hold")
                                       else [["p1"], ["lib/b.py:9 bad"]])
    else:
        assert errors == []
    if route in ("batch-clears", "different-tree"):
        assert "g7_placeless" not in cl.wait_for_verdict.call_args.args[2]
        assert events == []
        assert owed_failures(team) == [["p1"]]
    elif route in ("single-send-back", "batch-hold"):
        assert events == [(team, rec, None, "p1")]
        if route == "batch-hold":
            assert any(c.args[1] == "REQUEST" and "p1" in c.args[2] for c in team.notify.call_args_list)
    else:
        if not raises:
            expected_events = [(team, rec, None, "p1"), (team, rec, "lib/b.py:9", "lib/b.py:9 bad")]
            assert events == expected_events + ([] if route == "nothing-lands" else ["publish"])
        elif route != "nothing-lands":
            assert events[-1] == "publish"
