# codechi:test zit
import inspect
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace

import pytest

from dan.landing.cases.real_join_case import real_join_case
from dan.landing.features.store import FeatureStore
from dan.model.feature import Feature


@pytest.fixture
def slot_case(tmp_path, monkeypatch, request):
    binary = os.environ.get("CCWKO_FEATURE_BINARY")
    if not binary:
        pytest.skip("CCWKO_FEATURE_BINARY must name the pinned ccwko binary")
    setup = real_join_case(tmp_path, monkeypatch, request.addfinalizer, feature=True)
    local_bin = tmp_path / "home/.local/bin"
    local_bin.mkdir(parents=True)
    pinned = Path(binary).resolve(strict=True)
    (local_bin / "ccwko").symlink_to(pinned)
    if not all(hasattr(setup.ports, name) for name in ("feature_policy", "promotion_store", "rejection_history")):
        pytest.skip("waiting for real policy, rejection history and canonical store program wiring")
    policy = setup.ports.feature_policy
    assert Path(policy.binary).resolve(strict=True) == pinned
    if (not hasattr(policy, "order") or not hasattr(policy, "order_state") or not hasattr(policy, "close_evidence")
            or not hasattr(getattr(setup.ports, "promotion", None), "stored_results")
            or "attempt_of" not in inspect.signature(policy.cut).parameters):
        pytest.skip("waiting for Shared order, state, close evidence and result readback and attempt-aware cut")
    if not hasattr(Feature, "current_attempt"):
        pytest.skip("waiting for Shared's typed feature attempt chain")
    from dan.model.correction_result import CorrectionResult
    from dan.model.order_intent import OrderIntent
    from dan.model.rejection import Rejection

    store = Path(setup.ports.promotion_store)
    assert store.is_relative_to(tmp_path)
    root = Path(__file__).resolve().parents[3]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "lib")
    env["PATH"] = os.pathsep.join((str(local_bin), env["PATH"]))
    command = [sys.executable, str(root / "bin/codeteam-land"), str(setup.manifest)]

    def land(*args):
        return subprocess.run([*command, *args], cwd=tmp_path, env=env, text=True, capture_output=True)

    def ccwko(*args):
        result = subprocess.run([str(pinned), *args, "--store", str(store), "--json"],
                                cwd=tmp_path, env=env, text=True, capture_output=True)
        answer = json.loads(result.stdout)
        assert result.returncode == 0, answer
        return answer

    def change(*args):
        return ccwko(*args, "--at", "2026-12-29T12:00:00Z", "--actor", "test")

    def seed(name, *args, done_when="done"):
        change("cut", name, "--goal", "goal", "--done-when", done_when, *args)

    def close(name, group="app"):
        test_id = f"{name}-zone-test"
        push_id = f"{name}-push"
        change("join", name, "--revision", "rev1")
        change("zone-test-pass", name, "--revision", "rev1")
        change("push-verified", name, "--pushed", "rev1", "--remote", "rev1")
        change("result", name, "--result-id", test_id, "--name", "zone-test", "--outcome", "pass",
               "--revision", "rev1", "--scope", group, "--evidence", "receipt")
        change("result", name, "--result-id", push_id, "--name", "push-verified", "--outcome", "pass",
               "--revision", "rev1", "--scope", group, "--evidence", f"ref=refs/heads/{group}",
               "--evidence", "sha=rev1", "--evidence", f"zone-test-id={test_id}")
        change("close", name, "--removed", "--evidence", test_id, "--evidence", push_id)

    def reject(predecessor, successor, dependencies=(), submission="submission", root=None):
        setup.team.save_wo({"wo": predecessor, "zone": "app", "goal": "goal", "done": "done"})
        history = setup.ports.rejection_history
        root = predecessor if root is None else root
        history.record(root, Rejection(predecessor, submission, submission, ("review",),
                                      "2026-12-29T12:00:00Z"),
                       intent=OrderIntent("goal", "part", "parent", dependencies), team_root=setup.team.root)
        history.record_outcome(root, submission,
                               CorrectionResult(2 if submission == "second-submission" else 1, successor, "issue", False),
                               team_root=setup.team.root)

    def local_child(name, group, state, dependencies=(), parent="parent", joined=None):
        with FeatureStore(setup.ports, setup.team).edit() as features:
            child = {"id": name, "parent": parent, "group": group, "state": state,
                     "dependencies": list(dependencies), "unmet_dependencies": [], "cleanup_pending": False}
            if joined:
                child["joined"] = joined
            features[parent]["children"].append(child)

    result = land("wo-cut", "parent", "--goal", "goal", "--done", "done")
    assert result.returncode == 0, result.stderr
    from dan.model.order_identity import OrderIdentity
    parent = policy.order("parent", store=setup.ports.promotion_store)
    assert parent == OrderIdentity("parent", None, None, "goal", "done", None, ())
    return SimpleNamespace(setup=setup, land=land, ccwko=ccwko, change=change, seed=seed, close=close,
                           reject=reject, local_child=local_child, command=command, env=env, pinned=pinned,
                           local_bin=local_bin, tmp=tmp_path, store=store)


@pytest.mark.parametrize("holder_state", ["cut", "withdrawn"], ids=["open-holder", "withdrawn-holder"])
def test_wo_cut_refuses_unlinked_occupied_feature_slot(slot_case, holder_state):
    c = slot_case
    c.seed("holder", "--parent", "parent", "--group", "app")
    if holder_state == "withdrawn":
        c.change("withdraw", "holder", "--reason", "fixture")
    c.local_child("holder", "app", holder_state)
    before = c.ccwko("feature", "parent")
    result = c.land("wo-cut", "other", "--parent", "parent", "--group", "app", "--goal", "goal", "--done", "done")
    assert result.returncode == 3, result.stderr
    assert "group-taken" in result.stderr
    assert c.ccwko("feature", "parent") == before


@pytest.mark.parametrize("case", ["open", "closed", "withdrawn", "replay", "stale-after", "stale", "stale-open",
                                   "tip-open", "foreign-parent", "wrong-group", "ambiguous", "missing", "chained",
                                   "landed-metadata"])
def test_wo_cut_attempt_feature_slot(slot_case, case):
    c = slot_case
    dependencies = ("producer",) if case in ("closed", "withdrawn", "replay", "chained") else ()
    if dependencies:
        c.seed("producer", "--parent", "parent", "--group", "web")
        c.close("producer", "web")
        c.setup.git(c.setup.repo, "branch", "zone/web", "main")
        c.local_child("producer", "web", "closed", joined=c.setup.old)
    if case == "foreign-parent":
        c.seed("foreign", "--group", "web")
    parent = "foreign" if case == "foreign-parent" else "parent"
    group = "web" if case == "wrong-group" else "app"
    if case != "missing":
        c.seed("holder", "--parent", parent, "--group", group, "--evidence", "seed-evidence",
               *(["--depends-on", "producer"] if dependencies else []),
               done_when="retained done" if case == "landed-metadata" else "done")
        if case == "withdrawn":
            c.change("withdraw", "holder", "--reason", "fixture")
        elif case != "open":
            c.close("holder", group)
        if parent == "parent":
            c.local_child("holder", group, "cut" if case == "open" else "withdrawn" if case == "withdrawn" else "closed",
                          dependencies)
    if case in ("stale", "chained", "stale-open", "tip-open"):
        c.seed("tip", "--parent", "parent", "--group", "app", "--attempt-of", "holder", "--evidence", "seed-evidence",
               *(["--depends-on", "producer"] if dependencies else []))
        if case in ("stale", "chained"):
            c.close("tip")
        c.local_child("tip", "app", "cut" if case in ("stale-open", "tip-open") else "closed", dependencies)
    if case == "ambiguous":
        c.seed("other", "--parent", "parent", "--group", "app")
        c.close("other")
        c.local_child("other", "app", "closed")
    predecessor = ("missing-predecessor-unique" if case == "missing" else
                   "tip" if case in ("chained", "tip-open") else "holder")
    if case == "chained":
        c.reject("holder", "tip", dependencies)
        history = c.setup.ports.rejection_history
        history.consume("holder", "submission", successor="tip", team_root=c.setup.team.root)
        entry = history.entry_for_order("holder", team_root=c.setup.team.root, successor="tip")
        assert (entry.root, entry.consumed_by) == ("holder", "tip")
        c.reject("tip", "successor", dependencies, submission="second-submission", root="holder")
        entry = history.entry_for_order("tip", team_root=c.setup.team.root, successor="successor")
        assert entry.root == "holder"
    else:
        c.reject(predecessor, "successor", dependencies)
    if predecessor == "tip":
        c.setup.team.save_wo({"wo": "tip", "zone": "app", "goal": "goal", "done": "done", "attempt_of": "holder"})
    if case == "landed-metadata":
        c.setup.team.wo_file(predecessor).unlink()
        assert not c.setup.team.wo_file(predecessor).with_suffix(".retired.json").exists()
        assert not (c.setup.team.root / "wo/app" / predecessor).exists()
        c.setup.team.log({"landed": predecessor, "zone": "app", "done": "retained done",
                          "commit": "rev1", "ref": "refs/heads/app", "sha": "rev1"})
    before = c.ccwko("feature", "parent")
    if case == "withdrawn":
        files = {path.relative_to(c.store): path.read_bytes() for path in c.store.rglob("*") if path.is_file()}
        history = c.setup.ports.rejection_history.entry_for_order(
            predecessor, team_root=c.setup.team.root, successor="successor")
    result = c.land("wo-cut", "--attempt-of", predecessor, "successor")
    if case == "withdrawn":
        assert result.returncode == 3, result.stderr
        assert "predecessor-not-closed" in result.stderr
        assert predecessor in result.stderr and "designer" in result.stderr.lower()
        assert c.ccwko("feature", "parent") == before
        assert {path.relative_to(c.store): path.read_bytes() for path in c.store.rglob("*") if path.is_file()} == files
        assert not c.setup.team.wo_file("successor").exists()
        assert not (c.setup.team.root / "wo/app" / "successor").exists()
        assert c.setup.ports.rejection_history.entry_for_order(
            predecessor, team_root=c.setup.team.root, successor="successor") == history
        return
    if case in ("open", "stale", "stale-open", "tip-open", "foreign-parent", "wrong-group", "ambiguous", "missing"):
        assert result.returncode == 3, result.stderr
        assert ("attempt-still-open" if case in ("open", "tip-open") else "group-taken") in result.stderr
        if case == "stale-open":
            assert "attempt-still-open" not in result.stderr
        if case == "tip-open":
            assert "group-taken" not in result.stderr
        if case == "missing":
            assert predecessor in result.stderr
        assert c.ccwko("feature", "parent") == before
        return
    assert result.returncode == 0, result.stderr
    record = c.ccwko("show", "successor")["record"]
    assert (record["id"], record["parent"], record["group"], record["attempt_of"]) == (
        "successor", "parent", "app", predecessor)
    assert record.get("dependencies", []) == list(dependencies)
    if case == "landed-metadata":
        local = c.setup.team.wo("successor")
        assert (local["wo"], local["zone"], local["goal"], local["done"], local["parent"],
                local["part"], local["attempt_of"]) == (
                    "successor", "app", "goal", "retained done", "parent", "part", "holder")
        assert (record["goal"], record["done_when"]) == ("goal", "retained done")
        history = c.setup.ports.rejection_history.entry_for_order(
            "holder", team_root=c.setup.team.root, successor="successor")
        assert history.consumed_by == "successor"
        assert local["correction"] == {"root": history.root, "submission_id": "submission", "successor": "successor"}
        local_bytes = c.setup.team.wo_file("successor").read_bytes()
    if case in ("closed", "replay", "landed-metadata"):
        after = c.ccwko("feature", "parent")
        files = {path.relative_to(c.store): path.read_bytes() for path in c.store.rglob("*") if path.is_file()}
        again = c.land("wo-cut", "--attempt-of", predecessor, "successor")
        assert again.returncode == 0, again.stderr
        assert c.ccwko("show", "successor")["record"] == record
        assert c.ccwko("feature", "parent") == after
        assert {path.relative_to(c.store): path.read_bytes() for path in c.store.rglob("*") if path.is_file()} == files
        if case == "landed-metadata":
            assert c.setup.team.wo_file("successor").read_bytes() == local_bytes
            assert c.setup.ports.rejection_history.entry_for_order(
                "holder", team_root=c.setup.team.root, successor="successor") == history
    if case == "stale-after":
        c.reject("holder", "stale-successor", submission="second-submission")
        after = c.ccwko("feature", "parent")
        stale = c.land("wo-cut", "--attempt-of", "holder", "stale-successor")
        assert stale.returncode == 3, stale.stderr
        assert "group-taken" in stale.stderr
        assert c.ccwko("feature", "parent") == after


def test_wo_cut_concurrent_feature_slot_writers(slot_case):
    c = slot_case
    trace = c.tmp / "trace.jsonl"
    launcher = c.local_bin / "ccwko"
    launcher.unlink()
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import json, os, subprocess, sys\n"
        "def log(phase):\n"
        f"    fd = os.open({str(trace)!r}, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)\n"
        "    os.write(fd, (json.dumps([os.environ['RACE_WRITER'], sys.argv[1], phase]) + '\\n').encode())\n"
        "    os.close(fd)\n"
        "log('start')\n"
        f"result = subprocess.run([{str(c.pinned)!r}, *sys.argv[1:]])\n"
        "log('finish')\n"
        "sys.exit(result.returncode)\n"
    )
    launcher.chmod(0o755)
    barrier = Barrier(2)

    def run_writer(name):
        env = {**c.env, "RACE_WRITER": name}
        barrier.wait()
        return subprocess.run([*c.command, "wo-cut", name, "--parent", "parent", "--group", "app",
                               "--goal", "goal", "--done", "done"], cwd=c.tmp, env=env,
                              text=True, capture_output=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {name: pool.submit(run_writer, name) for name in ("racer-a", "racer-b")}
        results = {name: future.result() for name, future in futures.items()}
    winners = [name for name, result in results.items() if result.returncode == 0]
    assert len(winners) == 1, results
    winner = winners[0]
    loser = next(name for name in results if name != winner)
    assert results[loser].returncode == 3 and "group-taken" in results[loser].stderr
    feature = c.ccwko("feature", "parent")
    assert [(child["id"], child["state"]) for child in feature["children"]] == [(winner, "cut")]
    events = [tuple(json.loads(line)) for line in trace.read_text().splitlines()]
    for name in (winner, loser):
        assert (events.index((name, "show", "start")) < events.index((name, "show", "finish"))
                < events.index((name, "feature", "start")) < events.index((name, "feature", "finish"))), events
    assert (events.index((winner, "feature", "finish")) < events.index((winner, "cut", "start"))
            < events.index((winner, "cut", "finish")) < events.index((loser, "show", "start"))), events
