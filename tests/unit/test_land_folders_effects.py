"""Effects that must survive retries and interrupted folder removal."""
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import changes, cut, guards, rebase, receipts, reviews
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


def test_review_rollback_keeps_earlier_and_concurrent_rows():
    ports = folder_case(FindingsLock=lambda team: nullcontext(), now=lambda: "now")
    team = RequestTeam(ports)
    rec = {"zone": "api", "wo": "w"}
    path = team.dir / "reviews/api.jsonl"
    ports.files.ensure_folder(path.parent)
    ports.files.write(path, "previous\n")
    with pytest.raises(SystemExit):
        with reviews.carry_review_fails(ports, team, rec, [{"review": "r", "unit": "a"}]):
            assert json.loads(ports.files.read_text(path).splitlines()[1]) == {
                **rec, "review": "r", "unit": "a", "time": "now", "findings": None}
            ports.files.append(path, "other\n")
            raise SystemExit(1)
    assert ports.files.read_text(path) == "previous\nother\n"


def test_guard_filters_security_and_passing_rows():
    tree = Path("/request")
    ports = folder_case(tree, "/git", run=Mock(return_value=SimpleNamespace(stdout="/git\n", returncode=0)))
    ports.files.write("/git/codeteam-test-guards.json", json.dumps({"reviews": [
        {"verdict": "PASS"}, {"verdict": "FAIL", "security": True},
        {"verdict": "FAIL", "unit": "u", "findings": [{"kind": "security"}, {"kind": "logic"}]}]}))
    assert reviews.review_fails(ports, tree) == [{"unit": "u", "review": None, "time": None,
                                                "findings": [{"kind": "logic", "where": None, "reason": None}]}]


def test_clone_only_build_outputs_once():
    ports = folder_case("/zone", "/request", source_mtimes=Mock())
    for name in ("DerivedData", "cargo-target", "target"):
        ports.files.ensure_folder("/zone/" + name)
        ports.files.write(f"/zone/{name}/binary", b"\xff")
    zone, request = Path("/zone"), Path("/request")
    cut.clone_build_output(ports, zone, request)
    ports.files.write("/request/DerivedData/binary", b"work")
    cut.clone_build_output(ports, zone, request)
    ports.source_mtimes.assert_called_once_with(zone, request)
    assert ports.files.read_bytes("/zone/DerivedData/binary") == b"\xff"
    assert ports.files.read_bytes("/request/DerivedData/binary") == b"work"
    assert ports.files.read_bytes("/request/cargo-target/binary") == b"\xff"
    assert not ports.files.exists("/request/target")


def test_binary_diff_tracks_sparse_untracked_files():
    ports = folder_case()
    team = RequestTeam(ports)

    history = ports.git_history
    history.init("/work")
    files = history.working("/work").files
    files.update({"app/tracked": b"base", "other/tracked": b"base"})
    history.stage("/work")
    history.commit("/work", "base")
    files.update({"app/tracked": b"\0binary", "other/tracked": b"omitted", "app/staged": b"staged"})
    history.stage("/work")
    files.update({"app/new file": b"new", "other/untracked": b"omitted"})
    path = changes.save_unsaved_diff(ports, team, {"wo": "w", "tree": "/work", "paths": ["app"]})
    assert path == team.dir / "discarded/w-19700101T000140Z.diff"
    patch = ports.files.read_bytes(path)
    assert b"GIT binary patch" in patch and b"app/tracked" in patch
    assert b"app/staged" in patch and b"+staged" in patch
    assert b"app/new file" in patch and b"+new" in patch
    assert b"other/" not in patch and b"omitted" not in patch


def test_cwd_ignores_self_and_sibling_prefix():
    ports = folder_case("/work", pid=11)
    ports.proc.programs["lsof"] = lambda call: (0, Result(0, b"p11\nn/work\np12\nn/work-2\np13\nn/work/a\n"))
    assert changes.live_cwd_pid(ports, Path("/work")) == 13


def test_receipts_replay_twice():
    ports = folder_case("/work")
    folder = Path("/work")
    before = {"validation/jin/a": b"before", "validation/jin/b": b"removed"}
    after = {"validation/jin/a": b"after", "validation/jin/sub/c": b""}
    receipts.replay_receipts(ports, folder, before)
    delta = receipts.receipts_file_set(receipts.receipt_files(ports, folder), after)
    assert delta == {**after, "validation/jin/b": None}
    for _ in range(2):
        receipts.replay_receipts(ports, folder, delta)
        assert receipts.receipt_files(ports, folder) == after


def test_orchestrator_batch_requires_pending_g7():
    ports = folder_case(zone_coordinator=lambda team, zone: "orc")
    team = RequestTeam(ports)
    ports.env["CODETEAM_SESSION"] = "orc"
    ports.files.write(team.dir / guards.LANDING_FILE, "{}")
    guards.require_seat(ports, team, "land-change", batch=True)
    ports.files.write(team.dir / guards.LANDING_FILE, '{"g7_started":"now"}')
    with pytest.raises(SystemExit) as exc:
        guards.require_seat(ports, team, "land-change", batch=True)
    assert exc.value.code == 5


@pytest.mark.parametrize("zone,own,expected", [
    ([], ["train.py"], []),
    (["train.py"], [], []),
    (["train.py"], ["train.py"], ["train.py"]),
    (["other.py"], ["train.py"], []),
    (["left"], ["right"], ["test_shared.py"]),
    (["pkg/validation/jin/code"], ["pkg/validation/jin/code"], ["pkg/validation/jin/code"]),
], ids=["zone-receipts", "request-receipts", "shared-input", "disjoint", "shared-reach", "nested-code"])
def test_rebase_touch_excludes_receipts_and_intersects_tests(landing_case, zone, own, expected):
    ports, team = landing_case
    git, tree = ports.git_history, str(team.repo)
    git.init(tree)
    base = git.commit(tree, "cut", allow_empty=True)

    def commit(side, paths):
        files = git.working(tree).files
        for path in [*paths, "validation/jin/check/result.json", ".jin/state"]:
            files[path] = side.encode()
        git.stage(tree)
        return git.commit(tree, side)

    tip = commit("zone", zone)
    git.checkout(tree, base, detached=True)
    commit("request", own)

    def affected(call):
        assert call.argv[:-1] == ("ccting", "affected", "-j", "-p", tree)
        path = call.argv[-1]
        assert path in zone + own
        tests = [{"file": "test_shared.py"}] if path in ("left", "right") else []
        return 0, Result(0, json.dumps({"affectedTests": tests}).encode())

    if zone and own:
        ports.find_tool = lambda name: (name, [])
        ports.proc.programs["ccting"] = affected
    assert rebase.rebase_touch(ports, tree, tip) == expected


@pytest.mark.parametrize("reason,detail", [
    ("incomplete-index", "Ting must complete its index"),
    ("unresolved", "owning lane.*train.py"),
])
def test_incomplete_reach_cannot_pick_rebase_checks(landing_case, reason, detail):
    ports, team = landing_case

    def affected(call):
        issue = {"kind": reason, "file": call.argv[-1]}
        answer = {"affectedTests": [], "completeness": {"reasons": [issue]}}
        return 0, Result(0, json.dumps(answer).encode())

    ports.proc.programs["ccting"] = affected
    with pytest.raises(ValueError, match=detail):
        rebase._reach(ports, "ccting", str(team.repo), ["train.py"])


@pytest.mark.parametrize("ting", ["missing", "not-initialized"])
def test_rebase_touch_without_ting_intersects_changed_files(landing_case, ting, capsys):
    ports, team = landing_case
    git, tree = ports.git_history, str(team.repo)
    git.init(tree)
    base = git.commit(tree, "cut", allow_empty=True)

    def commit(side, paths):
        files = git.working(tree).files
        for path in paths:
            files[path] = side.encode()
        git.stage(tree)
        return git.commit(tree, side)

    tip = commit("zone", ["jin.toml", "lab/a.py"])
    git.checkout(tree, base, detached=True)
    commit("request", ["jin.toml", "lab/b.py"])
    if ting == "missing":
        ports.find_tool = lambda name: (None, [])
    else:
        ports.find_tool = lambda name: (name, [])
        ports.proc.programs["ccting"] = lambda call: (0, Result(0, b"Ting not initialized"))
    assert rebase.rebase_touch(ports, tree, tip) == ["jin.toml"]
    assert "rebase checks from changed files only" in capsys.readouterr().out


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, changes, 'git')
    isolate(monkeypatch, cut, 'now')
    isolate(monkeypatch, reviews, 'FindingsLock', 'now', 'run')


@pytest.mark.parametrize("who", [None, "", "Builder-X", "Orc-Custom", "orc", "Coord-land", "Kong"])
@pytest.mark.parametrize("command,batch", [("land-change", True), ("land-change", False), ("land-verdict", False)])
def test_session_grants_apply_only_to_the_named_integrator_or_pending_batch(who, command, batch, capsys):
    ports = folder_case(zone_coordinator=lambda team, zone: "Orc-Custom")
    team = RequestTeam(ports)
    team.m["assistants"] = [{"agent": "integration-builder", "name": "Builder-X"}]
    if who is not None:
        ports.env["CODETEAM_SESSION"] = who
    path = team.dir / guards.LANDING_FILE
    ports.files.write_text(path, "{}")
    if not who or who == "Builder-X" or (who == "Orc-Custom" and batch):
        guards.require_seat(ports, team, command, batch=batch)
        assert not capsys.readouterr().err
    else:
        with pytest.raises(SystemExit) as refusal:
            guards.require_seat(ports, team, command, batch=batch)
        assert refusal.value.code == 5 and "Builder-X" in capsys.readouterr().err
    assert ports.files.read_text(path) == "{}"
