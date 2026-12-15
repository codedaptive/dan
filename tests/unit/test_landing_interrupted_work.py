"""Recovery and retirement using fake work trees and a simulated signal boundary."""
import json
import signal
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.queue import commands, merge, submit
from dan.landing.shared.records import read_record, save_record
from dan.model.errors import FileError
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    team = RequestTeam(ports)
    ports.files.ensure_folder(team.dir / "queue")
    return team, ports


@pytest.mark.parametrize("state,restore", [
    ("branch", False), ("top", False), ("moved", False), ("dirty", False),
    ("merging", False), ("own", True), ("merge", True),
])
def test_restore_only_clean_detached_tip_or_its_set_merge(case, monkeypatch, capsys, state, restore):
    team, ports = case
    rec = dict(tree=str(team.repo), wo="w", branch="wo/z/w")
    checked = []

    def git(p, tree, op, *words, **kw):
        if op == "checkout":
            checked.append(words)
            return
        ref = words[-1]
        if op == "symbolic-ref":
            return SimpleNamespace(returncode=int(state != "branch"))
        if ref == "MERGE_HEAD":
            return SimpleNamespace(returncode=int(state != "merging"))
        return SimpleNamespace(stdout="tip" if ref != "HEAD" or state == "own" else "head")

    def out(p, tree, op, *words):
        if op == "status":
            return "M file" if state == "dirty" else ""
        return {"top": "head tip", "moved": "head old partner"}.get(state, "head tip partner")

    monkeypatch.setattr(merge, "git", git)
    monkeypatch.setattr(merge, "out", out)
    merge.put_back_set_merge(rec, ports=ports)
    assert checked == ([("-q", "wo/z/w")] if restore else [])
    assert ("put back on wo/z/w" in capsys.readouterr().out) == restore


@pytest.mark.parametrize("name,code", [("SIGTERM", 143), ("SIGHUP", 129)])
def test_signal_exit_unwinds_admission_and_restores_handlers(case, monkeypatch, capsys, name, code):
    team, ports = case
    events = []

    @contextmanager
    def handlers(handler):
        ports.handler = handler
        try:
            yield
        finally:
            events.append("restore")

    @contextmanager
    def admission(*args, **kwargs):
        try:
            yield
        finally:
            events.append("release")

    ports.term_handlers = handlers
    monkeypatch.setattr(submit, "stage_admit", admission)
    monkeypatch.setattr(submit, "v54_unmoved", Mock(return_value=False))
    monkeypatch.setattr(submit, "check_and_queue", lambda *a, **kw: ports.handler(getattr(signal, name), None))
    with pytest.raises(SystemExit) as stopped:
        submit.cmd_land(team, SimpleNamespace(wo="one", with_=["two"], untested=False), ports=ports)
    assert stopped.value.code == code and events == ["release", "restore"]
    assert f"stopped ({name})" in capsys.readouterr().err


@pytest.mark.parametrize("state", ["unknown", "plain", "worktree"])
def test_unregistered_retirement_requires_force_or_archives_branch(case, monkeypatch, state, capsys):
    team, ports = case
    folder = team.root / "wo/z/half"
    args = SimpleNamespace(wo="half", force=False, reason=None)
    if state != "unknown":
        ports.files.ensure_folder(folder)
    if state == "worktree":
        ports.files.write_text(folder / ".git", "gitdir: elsewhere")
    monkeypatch.setattr(commands, "security_findings", Mock(return_value=[]))
    monkeypatch.setattr(commands, "out", Mock(return_value=""))

    def git(p, repo, action, *args, **kw):
        if (action, args[0]) == ("worktree", "remove"):
            ports.files.remove_tree(folder)
        return SimpleNamespace(stdout="tip" if action == "rev-parse" and state == "worktree" else "", returncode=0)

    run = Mock(side_effect=git)
    monkeypatch.setattr(commands, "git", run)
    if state != "worktree":
        with pytest.raises(SystemExit):
            commands.cmd_wo_retire(team, args, ports=ports)
        if state == "unknown":
            assert "unknown work order" in capsys.readouterr().err
            return
        assert "--force" in capsys.readouterr().err
        args.force = True
    commands.cmd_wo_retire(team, args, ports=ports)
    if state == "worktree":
        run.assert_any_call(ports, team.repo, "update-ref", "refs/archive/wo/half", "tip")
    assert not ports.files.exists(folder)
    assert json.loads(ports.files.read_text(team.dir / "wo/half.retired.json"))["unregistered"]


@pytest.mark.parametrize("own", [None, [], ["feature/z.py", "shared.lock", "feature/*.py"]])
def test_sparse_request_expands_dependencies_and_deduplicates_root_files(case, own):
    team, ports = case
    team.zones = {"app": ["default/app"], "dep": ["deps/lib", "deps/tools"]}
    team.m = {"lanes": [{"name": "app", "deps": ["dep"]}], "land": {"root_files": ["shared.lock", "root-*.lock"]}}
    ports.history.file_list = Mock(return_value=["default/app/x", "deps/lib/x", "deps/tools/x", "shared.lock",
                                                "feature/z.py", "feature/a.py", "root-z.lock", "root-a.lock"])
    expected = (["feature/z.py", "shared.lock", "feature/a.py", "deps/lib", "deps/tools"] if own else
                ["default/app", "deps/lib", "deps/tools", "shared.lock"])
    assert zone_folder_paths(ports, team, "app", own, at="HEAD") == expected + ["root-a.lock", "root-z.lock"]


def test_record_publishes_one_whole_durable_document(case, monkeypatch):
    team, ports = case
    path = team.wo_file("w")
    write = Mock(wraps=ports.files.write_atomic)
    monkeypatch.setattr(ports.files, "write_atomic", write)
    save_record(ports, path, {"n": 2})
    write.assert_called_once_with(path, '{\n "n": 2\n}\n', durable=True)
    assert team.wo("w") == {"n": 2}


@pytest.mark.parametrize("fault", ["vanished", "torn", "denied"])
def test_cleanup_skips_only_missing_or_torn_records(case, monkeypatch, fault):
    from dan.landing.folders import cleanup

    team, ports = case
    first = team.wo_file("a")
    ports.files.write_text(first, '{"wo":')
    later = dict(wo="b", zone="app", tree="/missing", joined="now", workspace="rwt-b")
    team.save_wo(later)
    read = ports.files.read_text

    def raced(path):
        if path == first:
            if fault == "vanished":
                ports.files.remove(path)
            elif fault == "denied":
                raise PermissionError("denied")
        return read(path)

    monkeypatch.setattr(ports.files, "read_text", raced)
    monkeypatch.setattr(cleanup, "uncommitted", Mock(return_value=False))
    finish = Mock()
    monkeypatch.setattr(cleanup, "finish_joined_folder", finish)
    if fault == "denied":
        with pytest.raises(PermissionError):
            cleanup.remove_joined(ports, team, "app")
        finish.assert_not_called()
    else:
        cleanup.remove_joined(ports, team, "app")
        finish.assert_called_once_with(ports, team, later, "zit")


@pytest.mark.parametrize("is_request", [False, True])
@pytest.mark.parametrize("fails", [False, True])
def test_retirement_saves_before_removing_live_record(case, monkeypatch, is_request, fails):
    from dan.landing.folders import retirement

    team, ports = case
    rec = dict(wo="ticket", zone="app", tree="/missing")
    if is_request:
        rec["workspace"] = "ws"
    team.save_wo(rec)
    live = team.wo_file("ticket")
    old = ports.files.read_text(live)
    retired = live.with_suffix(".retired.json")
    expected = dict(rec, retired="fixed-time")
    monkeypatch.setattr(retirement if is_request else commands, "now", lambda _: "fixed-time")
    monkeypatch.setattr(commands, "git", Mock(return_value=SimpleNamespace(stdout="")))
    if fails:
        monkeypatch.setattr(ports.files, "write_atomic", Mock(side_effect=OSError("disk full")))

    def retire():
        if is_request:
            retirement.retire_request(ports, team, rec, "zit")
        else:
            commands.cmd_wo_retire(team, SimpleNamespace(wo="ticket", force=False, reason="done"), ports=ports)

    if fails:
        with pytest.raises(OSError, match="disk full"):
            retire()
        assert ports.files.read_text(live) == old
        assert not ports.files.exists(retired)
    else:
        retire()
        expected.update({"removed_by": "zit"} if is_request else {"retired_reason": "done"})
        assert ports.files.read_text(retired) == json.dumps(expected, indent=1) + "\n"
        assert not ports.files.exists(live)


def test_two_writers_publish_complete_records_in_completion_order(case, monkeypatch):
    team, ports = case
    path = team.wo_file("shared")
    old = {"wo": "shared", "writer": "initial"}
    team.save_wo(old)
    pending = []
    publish = ports.files.write_atomic

    def stage(target, text, *, durable):
        assert durable and target == path
        pending.append((target, text))

    monkeypatch.setattr(ports.files, "write_atomic", stage)
    for writer in ("A", "B"):
        save_record(ports, path, dict(old, writer=writer, payload=[writer] * 500))
        assert team.wo("shared") == old
    for writer, (target, text) in zip(("B", "A"), reversed(pending), strict=True):
        publish(target, text, durable=True)
        assert team.wo("shared") == dict(old, writer=writer, payload=[writer] * 500)
        assert list(ports.files.glob(path.parent, "*.json")) == [path]


def test_missing_record_default_does_not_hide_damage(landing_case):
    ports, team = landing_case
    path = team.wo_file("gone")
    assert read_record(ports.files, path, {}) == {}
    team.save_record(path, {"members": []})
    assert read_record(ports.files, path, {}) == {"members": []}
    ports.files.write_text(path, "{")
    with pytest.raises(json.JSONDecodeError):
        read_record(ports.files, path, {})
    with pytest.raises(FileError):
        read_record(ports.files, team.dir, {})
