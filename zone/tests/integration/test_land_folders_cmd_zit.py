# codechi:test zit
"""Unit tests for the zone integration test command."""
import json
from pathlib import Path
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from dan.adapters.git import GitAdapter
from dan.landing.folders import validation, zit
from dan.fakes.team import RequestTeam
from dan.model.errors import JjError
from dan.model.policy_fault import PolicyFault
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.landing.cases.bind_zone_tool import bind_zone_tool
from dan.testing.landing_folders import FakeLifecycle, folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("failure", ["widen-busy", "widen-other"])
def test_zit_folder_refresh_waits_outside_lock(monkeypatch, capsys, failure):
    ports = folder_case(now=lambda: "now", zone_set=lambda team, zone: None)
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True}
    team.zones = {"z": []}
    team.log = Mock()
    folder = Path("zone-folder")
    events = []
    ports.git_history.init(str(folder))
    ports.git_history.working(str(folder)).branch = "refs/heads/zone/z"
    ports.git_history.init(str(team.repo))
    ports.proc.programs["git"] = lambda inv: (0, Result(0))
    acquire, release = ports.files.lock, ports.files.unlock

    def lock_change(path, **kwargs):
        assert path == team.dir / "v55-change-z.lock"
        token = acquire(path, **kwargs)
        events.append("change-enter")
        return token

    def unlock_change(token):
        events.append("change-exit")
        release(token)

    ports.files.lock = lock_change
    ports.files.unlock = unlock_change
    ports.history.refresh_with = lambda *args, **kwargs: events.append("restore") or (None, ())
    error = JjError("list failed" if failure == "widen-other" else "ccwuji folder busy")
    if failure != "widen-other":
        error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                        "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    lock = MagicMock()
    lock.__enter__.side_effect = lambda: events.append("enter")
    lock.__exit__.side_effect = lambda *args: events.append("exit")
    first = True
    waits = []

    def widen(_folder, paths, *, wait=True):
        nonlocal first
        assert wait is False
        events.append("widen")
        if first and failure in ("widen-busy", "widen-other"):
            first = False
            raise error
        return ()

    def widen_for_run(_folder, paths, *, wait=True):
        nonlocal first
        waits.append(("widen_for_run", wait))
        events.append("widen_for_run")
        if wait is False and first and failure == "widen_for_run-busy":
            first = False
            raise error
        return ()

    def narrow(_folder, *, wait=True):
        nonlocal first
        waits.append(("narrow", wait))
        events.append("narrow")
        if wait is False and first and failure == "narrow-busy":
            first = False
            raise error
        return ()

    put = Mock()
    monkeypatch.setattr(validation, "standing_zit_pass", Mock(return_value=None))

    sleep = Mock(side_effect=lambda seconds: events.append("sleep") if seconds else None)
    ccjin = failure in ("widen_for_run-busy", "narrow-busy")
    run = Mock(side_effect=lambda *args: events.append("run") or (0 if ccjin else True))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(zit, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(validation, "zit_passes", run)
    monkeypatch.setattr(ports.clock, "sleep", sleep)
    ports.history.zit_lock = Mock(return_value=lock)
    ports.history.widen_folder = widen
    ports.history.widen_for_run = widen_for_run
    ports.history.narrow_folder = narrow
    ports.history_report = Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout="" if args[0] == "status" else "old-tip\n"))
    monkeypatch.setattr(ports.history.wuji, "refresh", put)

    exit_code = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="z", fresh=False))
    except SystemExit as exc:
        exit_code = exc.code
    out, err = capsys.readouterr()
    put.assert_not_called()
    if ccjin:
        assert waits == ([('widen_for_run', False), ('narrow', False), ('narrow', False)]
                         if failure == "narrow-busy" else
                         [('widen_for_run', False), ('widen_for_run', False), ('narrow', False)])
    if failure == "narrow-busy":
        assert exit_code is None
        assert out == "zit z: PASS\n"
        assert events == ["enter", "widen", "widen_for_run", "run", "narrow", "exit", "sleep", "enter", "narrow", "exit"]
        assert sum(call.args[0] > 0 for call in sleep.call_args_list) == 1
        return
    if failure == "widen_for_run-busy":
        assert exit_code is None
        assert out == "zit z: PASS\n"
        assert events == ["enter", "widen", "widen_for_run", "exit", "sleep", "enter", "widen",
                          "widen_for_run", "run", "narrow", "exit"]
        assert sum(call.args[0] > 0 for call in sleep.call_args_list) == 1
        return
    if failure == "widen-other":
        assert exit_code == 1
        assert (out, err) == ("", "zit z: list failed\n")
        assert events == ["enter", "change-enter", "widen", "change-exit", "exit",
                          "enter", "change-enter", "restore", "change-exit", "exit"]
        assert not any(call.args[0] > 0 for call in sleep.call_args_list)
        run.assert_not_called()
        return
    assert exit_code is None
    assert out == "zit z: PASS\n"
    assert len(err.splitlines()) == 1
    assert "folders.lock" in err and "zit z" in err
    assert sum(call.args[0] > 0 for call in sleep.call_args_list) == 1
    assert events == ["enter", "change-enter", "widen", "change-exit", "exit", "sleep",
                      "enter", "change-enter", "widen", "change-exit", "run", "change-enter",
                      "restore", "change-exit", "exit"]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation, 'now')
    isolate(monkeypatch, zit, 'now')


@pytest.mark.parametrize("result,jin", [
    ("pass", False), ("fail", False), ("error", False),
    ("restore-refused", False), ("restore-waits", False),
    pytest.param("restore-waits-past-deadline", False, id="restore-waits-past-deadline"),
    pytest.param("restore-ends-at-set-deadline", False, id="restore-ends-at-set-deadline"),
    pytest.param("restore-refused-past-deadline", False, id="restore-refused-past-deadline"),
    ("fail-restore-refused", False), ("error-restore-refused", False),
    pytest.param("restore-refused", True, id="jin-restore-refused"),
    pytest.param("restore-waits", True, id="jin-restore-waits"),
])
def test_set_refresh_and_restore_hold_one_lock(monkeypatch, result, jin, capsys, tmp_path):
    from contextlib import contextmanager

    folder = Path("zone-folder")
    members = [{"zone": zone} for zone in ("web", "app", "db")]
    ports = folder_case(zone_set=lambda *_: dict(members=members))
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True}
    deadline = 60 if result == "restore-ends-at-set-deadline" else 1800
    if result == "restore-ends-at-set-deadline":
        team.cfg["lock_wait_deadline_s"] = deadline
    fault_log = fault_log_path(ports.files.expanduser("~", strict=True))
    events = []
    restore_count = 0
    ports.git_history.init(str(folder))
    ports.git_history.working(str(folder)).branch = "refs/heads/zone/app"
    ports.git_history.init(str(team.repo))
    ports.proc.programs["git"] = lambda inv: (0, Result(0))
    acquire, release = ports.files.lock, ports.files.unlock
    change_tokens = set()

    def lock_change(path, **kwargs):
        token = acquire(path, **kwargs)
        if path == team.dir / "v55-change-app.lock":
            events.append("change-lock")
            change_tokens.add(token)
        return token

    def unlock_change(token):
        if token in change_tokens:
            events.append("change-unlock")
            change_tokens.remove(token)
        release(token)

    ports.files.lock = lock_change
    ports.files.unlock = unlock_change

    @contextmanager
    def lock(repo, bookmark):
        assert (repo, bookmark) == (team.repo, "zone/app")
        events.append("lock")
        try:
            yield
        finally:
            events.append("unlock")

    def refresh(path, partners, *, wait):
        nonlocal restore_count
        assert path == folder and not wait
        if partners:
            assert partners == ["web", "db"]
            events.append("merge")
            return "merge-tip", (("web", "w"), ("db", "d"))
        events.append("restore")
        restore_count += 1
        if (result in ("restore-refused", "fail-restore-refused", "error-restore-refused") or
                result == "restore-refused-past-deadline" and restore_count == 901):
            raise JjError("cannot restore")
        if result == "restore-waits-past-deadline" and restore_count in (900, 902):
            lines = ports.files.read_text(fault_log).splitlines() if ports.files.exists(fault_log) else []
            if restore_count == 900:
                assert lines == []
            else:
                assert len(lines) == 1 and "folders.lock is held by pid 5151" in lines[0]
        if (result == "restore-waits" and restore_count == 1 or
                result == "restore-waits-past-deadline" and restore_count <= 902 or
                result == "restore-ends-at-set-deadline" and restore_count <= 30 or
                result == "restore-refused-past-deadline" and restore_count <= 900):
            if result == "restore-ends-at-set-deadline":
                pid = 4242 if ports.clock.monotonic() < 30 else 4343
            else:
                pid = 4242 if ports.clock.monotonic() < deadline else 5151
            error = JjError("ccwuji folder busy")
            error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                            "lines": [f"the lock /repo/.git/wuji/locks/folders.lock is held by pid {pid}"]}
            raise error

    def run(bundle, owner, path, zone, merge):
        assert (bundle, owner, path, zone, merge) == (ports, team, folder, "app", "merge-tip")
        events.append("test")
        if result in ("error", "error-restore-refused"):
            raise ValueError("suite error")
        return result not in ("fail", "fail-restore-refused")

    ports.history.zit_lock = lock
    ports.history.refresh_with = refresh
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    if jin:
        def prove(path, *, level, base, env):
            assert (path, level, base) == (folder, "zit", None)
            events.append("test")
            return {"exit": 0, "tests": []}

        team.m = {"land": {"enabled": True, "jin": 2}, "env": {"TMPDIR": str(tmp_path)}}
        ports.here = tmp_path / "bin"
        ports.jin = SimpleNamespace(prove=prove)
    else:
        monkeypatch.setattr(zit, "plain_zit_run", run)
    args = SimpleNamespace(zone="app", fresh=False)
    if result == "pass":
        zit.cmd_zit(ports, team, args)
        assert "zit app: PASS" in capsys.readouterr().out
    elif result in ("error", "error-restore-refused"):
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == 1
        out, err = capsys.readouterr()
        assert "zit app: suite error" in err
        if result == "error-restore-refused":
            assert "zit app: zone folder not brought back to its zone: cannot restore" in err
    elif result in ("restore-waits", "restore-waits-past-deadline", "restore-ends-at-set-deadline"):
        exit_code = None
        try:
            zit.cmd_zit(ports, team, args)
        except SystemExit as exc:
            exit_code = exc.code
        assert exit_code is None
        assert capsys.readouterr().out == "zit app: PASS\n"
        if result == "restore-waits-past-deadline":
            assert restore_count == 903 and ports.clock.monotonic() == 1804
        if result == "restore-ends-at-set-deadline":
            assert restore_count == 31 and ports.clock.monotonic() == 60
    else:
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == (5 if result in ("restore-refused", "restore-refused-past-deadline") else 3)
        if result in ("restore-refused", "restore-refused-past-deadline"):
            assert capsys.readouterr().out == "zit app: REFUSED: zone folder not brought back to its zone: cannot restore\n"
            if result == "restore-refused-past-deadline":
                assert restore_count == 901 and ports.clock.monotonic() == 1800
        elif result == "fail-restore-refused":
            out, err = capsys.readouterr()
            assert out == "zit app: FAIL\n"
            assert "zit app: zone folder not brought back to its zone: cannot restore" in err
    expected_events = ["lock", "change-lock", "merge", "change-unlock", "test",
                       "change-lock", "restore", "change-unlock", "unlock"]
    if result in ("restore-waits", "restore-waits-past-deadline", "restore-ends-at-set-deadline",
                  "restore-refused-past-deadline"):
        expected_events += ["lock", "change-lock", "restore", "change-unlock", "unlock"] * (restore_count - 1)
    assert events == expected_events
    if result in ("restore-refused", "restore-waits", "restore-waits-past-deadline", "restore-ends-at-set-deadline",
                  "restore-refused-past-deadline"):
        lines = ports.files.read_text(fault_log).splitlines() if ports.files.exists(fault_log) else []
        if result == "restore-waits":
            assert lines == []
        elif result == "restore-refused":
            assert len(lines) == 1 and "zone folder not brought back to its zone" in lines[0]
        elif result == "restore-ends-at-set-deadline":
            assert len(lines) == 1 and "folders.lock is held by pid 4343" in lines[0]
            assert "pid 4242" not in lines[0]
        elif result == "restore-refused-past-deadline":
            assert len(lines) == 2
            assert any("folders.lock is held by pid 4242" in line for line in lines)
            assert any("zone folder not brought back to its zone" in line for line in lines)
        else:
            assert len(lines) == 1 and "folders.lock is held by pid 5151" in lines[0]
            assert "pid 4242" not in lines[0]
    if jin:
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        assert len(rows) == 1
        assert (rows[0]["zit"], rows[0]["commit"]) == ("zone/app", "merge-tip")


@pytest.mark.parametrize("case,exit_code,landed", [
    ("pass", None, True), ("fail", 3, False), ("refused", 5, True),
    ("moved", None, True), ("jin-moved", None, True), ("carried", None, True), ("set", None, False),
    pytest.param("saved-close-retry", None, True, id="saved-close-retry"),
    pytest.param("covered-run-fails", 3, True, id="covered-run-fails"),
    pytest.param("saved-close-unreadable-authority", 3, True, id="saved-close-unreadable-authority"),
    pytest.param("lifecycle-interrupted", None, True, id="lifecycle-interrupted"),
    pytest.param("multi-lifecycle-interrupted", None, True, id="multi-lifecycle-interrupted"),
    pytest.param("same-tip-unprepared-sibling", 3, True, id="same-tip-unprepared-sibling"),
    pytest.param("removal-interrupted", 3, True, id="removal-interrupted"),
    pytest.param("readback-interrupted", None, True, id="readback-interrupted"),
    pytest.param("readback-result-interrupted", None, True, id="readback-result-interrupted"),
    pytest.param("readback-withdrawn", None, True, id="readback-withdrawn"),
])
def test_cmd_zit_lands_only_the_restored_passing_tip(case, exit_code, landed, capsys, tmp_path, monkeypatch):
    ports = folder_case(now=lambda: "now", zone_set=lambda *_: (
        {"members": [{"zone": "app"}, {"zone": "web"}]} if case in ("refused", "set") else None))
    ports.env["CODETEAM_SESSION"] = "test-performer"
    monkeypatch.setattr(ports.clock, "now", lambda: 1735776000.0)
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True, "zone_remote": "/remote"}
    team.zones = {"app": ["app"]}
    folder = team.root / "zwt/app"
    ports.files.ensure_folder(folder)
    ports.here = Path("/tool/bin")
    git = ports.git_history
    git.init(str(team.repo))
    git.init(str(folder))
    git.working(str(folder)).branch = "refs/heads/zone/app"
    git.init("/remote")
    tip = git.commit(str(team.repo), "tip", allow_empty=True)
    moved = git.commit(str(team.repo), "later", allow_empty=True)
    git.update_ref(str(team.repo), "refs/heads/zone/app", tip)
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.history.widen_folder = lambda *_args, **_kwargs: None
    ports.history.file_list = lambda *_: ["app/file"]
    ports.history_report = GitAdapter(ports.proc, ports.files, env=ports.env, history=True).report
    if case == "jin-moved":
        team.m["land"]["jin"] = 2
        team.m["env"] = {"TMPDIR": str(tmp_path)}
        ports.jin = SimpleNamespace(prove=lambda *args, **kwargs: {"exit": 0, "tests": []})

    def refresh(_, partners, *, wait):
        if not partners and case == "refused":
            raise JjError("restore refused")
        return (tip, (("web", "partner-tip"),)) if partners and case == "set" else (None, ())

    ports.history.refresh_with = refresh
    ports.tree_files = lambda *_: []
    ports.zone_integration_tests = lambda *_: ["tests/integration/test_app.py"] if case == "fail" else []
    bind_zone_tool(ports)

    def git_command(inv):
        if case in ("moved", "jin-moved") and "diff" in inv.argv:
            return 0, Result(0, b"app/file\n")
        if "rev-parse" in inv.argv and inv.argv[1:3] != ("-C", str(folder)):
            return 0, Result(0, tip.encode())
        if "rev-parse" in inv.argv:
            head = git.resolve(str(team.repo), "refs/heads/zone/app")
            if case in ("moved", "jin-moved") and head == tip:
                git.update_ref(str(team.repo), "refs/heads/zone/app", moved)
            value = head if inv.argv[-1] == "HEAD" else git.resolve(str(team.repo), "refs/heads/zone/app")
            return 0, Result(0, value.encode())
        return 0, Result(0)

    ports.proc.programs["git"] = git_command
    if case in ("saved-close-retry", "covered-run-fails", "saved-close-unreadable-authority", "lifecycle-interrupted",
                "multi-lifecycle-interrupted", "same-tip-unprepared-sibling", "removal-interrupted", "readback-interrupted",
                "readback-result-interrupted", "readback-withdrawn"):
        team.m["land"]["jin"] = 2
        team.m["env"] = {"TMPDIR": str(tmp_path)}
        prove = Mock(return_value={"exit": 0, "tests": [{"result_id": "zit-receipt", "answered": True}]})
        ports.jin = SimpleNamespace(prove=prove)
        ports.promotion_store = team.root / "ccwko/store"
        ports.actor = "land"
        orders = ("one", "two") if case in ("multi-lifecycle-interrupted", "same-tip-unprepared-sibling") else ("one",)
        stored = {order: [] for order in orders}
        def record_result(order, result, **kwargs):
            if case in ("readback-interrupted", "readback-result-interrupted", "readback-withdrawn") and result.name == "push-verified":
                rec = team.wo(order)
                assert rec["push_readback"] == {
                    "revision": tip, "ref": "refs/heads/zone/2.x/app", "sha": tip,
                    "at": "2025-01-03T00:00:00Z", "actor": "push-performer"}
                assert rec["pending_close_ids"] == [stored[order][0].id, result.id]
                assert result.id != stored[order][0].id
                if case == "readback-result-interrupted":
                    stored[order].append(result)
                raise KeyboardInterrupt
            stored[order].append(result)

        record = Mock(side_effect=record_result)
        ports.promotion = SimpleNamespace(
            record_result=record,
            stored_results=lambda order, **kwargs: SimpleNamespace(state="results" if stored[order] else "empty",
                                                                   results=tuple(stored[order])),
        )
        close = Mock(side_effect=PolicyFault("close interrupted") if case in (
            "saved-close-retry", "covered-run-fails", "saved-close-unreadable-authority") else None)
        lifecycle = FakeLifecycle()
        lifecycle.register(ports.promotion_store, *orders)

        def join_report(order, *, store, at, actor, revision, set=None):
            if case in ("multi-lifecycle-interrupted", "same-tip-unprepared-sibling") and not lifecycle.history:
                for wo in orders:
                    proof = team.wo(wo)["verified_close"]
                    assert (proof["revision"], proof["ref"], proof["sha"]) == (tip, "refs/heads/zone/2.x/app", tip)
                    assert proof["ids"] == [result.id for result in stored[wo]]
                    assert [result.name for result in stored[wo]] == ["zone-test", "push-verified"]
            return lifecycle.report_join(order, store=store, at=at, actor=actor, revision=revision, set=set)

        report_join = Mock(side_effect=join_report)
        report_test = Mock(side_effect=lifecycle.report_zone_test)

        def report_push(order, *, store, at, actor, pushed, remote):
            answer = lifecycle.report_push_verified(order, store=store, at=at, actor=actor, pushed=pushed,
                                                    remote=remote)
            if case in ("lifecycle-interrupted", "multi-lifecycle-interrupted", "same-tip-unprepared-sibling") and order == "one":
                raise RuntimeError("report interrupted after recording")
            return answer

        report_verified = Mock(side_effect=report_push)
        ports.feature_policy = SimpleNamespace(
            order_state=lambda *args, **kwargs: "open", close=close,
            lifecycle_facts=lifecycle.lifecycle_facts,
            report_join=report_join, report_zone_test=report_test, report_push_verified=report_verified)
        trees = {order: team.root / "wo/app" / order for order in orders}
        for order, tree in trees.items():
            ports.files.ensure_folder(tree)
            ports.files.write_text(tree / ".git", "worktree")
            team.save_wo({"wo": order, "zone": "app", "workspace": order, "tree": str(tree), "joined": "now",
                          "join_receipt": {"revision": tip, "set": None, "at": "2025-01-01T00:00:00Z",
                                           "actor": "join-performer"}})
            git.update_ref(str(team.repo), f"refs/heads/req/app/{order}", tip)
        ports.find_tool = lambda _: ("ccting", [])
        ports.proc.programs["ccting"] = lambda _: (0, Result(0))
        if case != "readback-withdrawn":
            zone_tool = ports.zone_tool()
            zone_tool.review_findings = lambda _: []
            ports.zone_tool = lambda: zone_tool
            ports.files.ensure_folder("/tool/zone")
            ports.files.write_text("/tool/zone/zone.mk", "")

            def removal_git_command(inv):
                if "rev-parse" in inv.argv and "--show-toplevel" in inv.argv:
                    return 0, Result(0, str(inv.cwd).encode())
                return git_command(inv)

            def make_command(inv):
                args = ("--no-print-directory", "-C", str(inv.cwd), "-f", "/tool/zone/zone.mk", "zone-clean")
                assert inv.argv in (("make", "-n", *args), ("make", *args))
                return 0, Result(0)

            ports.proc.programs["git"] = removal_git_command
            ports.proc.programs["make"] = make_command

        def remove(repo, workspace):
            if case in ("readback-interrupted", "readback-result-interrupted"):
                assert team.wo(workspace)["push_readback"] == readback_receipt
                assert [result.id for result in stored[workspace]] == pending_ids
                assert report_join.called and report_test.called and report_verified.called
            ports.files.remove_tree(trees[workspace])
            if case == "removal-interrupted":
                raise KeyboardInterrupt

        ports.history.remove_folder = Mock(side_effect=remove)
        push = Mock(wraps=git.push_ref)
        git.push_ref = push
        remote_refs = git.remote_refs

        def readback(*args, **kwargs):
            answer = remote_refs(*args, **kwargs)
            if answer.get("refs/heads/zone/2.x/app") == tip:
                ports.env["CODETEAM_SESSION"] = "push-performer"
                monkeypatch.setattr(ports.clock, "now", lambda: 1735862400.0)
            return answer

        git.remote_refs = readback
        args = SimpleNamespace(zone="app", fresh=False)
        if case in ("removal-interrupted", "readback-interrupted", "readback-result-interrupted", "readback-withdrawn"):
            with pytest.raises(KeyboardInterrupt):
                zit.cmd_zit(ports, team, args)
        elif case in ("lifecycle-interrupted", "multi-lifecycle-interrupted", "same-tip-unprepared-sibling"):
            with pytest.raises(RuntimeError, match="report interrupted"):
                zit.cmd_zit(ports, team, args)
        else:
            try:
                zit.cmd_zit(ports, team, args)
            except SystemExit:
                pass
        if case == "readback-withdrawn":
            from dan.landing.folders.zone_push import land_zone

            rec = team.wo("one")
            assert rec["push_readback"] == {
                "revision": tip, "ref": "refs/heads/zone/2.x/app", "sha": tip,
                "at": "2025-01-03T00:00:00Z", "actor": "push-performer"}
            assert "verified_close" not in rec
            assert len(rec["pending_close_ids"]) == 2
            assert rec["pending_close_ids"][0] == stored["one"][0].id
            assert rec["pending_close_ids"][1] == record.call_args.args[1].id
            assert rec["pending_close_ids"][1] != stored["one"][0].id
            results_before = tuple(stored["one"])
            record_count = record.call_count
            ports.feature_policy.order_state = Mock(return_value="withdrawn")
            capsys.readouterr()
            assert land_zone(ports, team, "app", moved) == 0
            assert ports.feature_policy.order_state.called
            assert (prove.call_count, push.call_count, ports.history.remove_folder.call_count) == (1, 2, 0)
            assert git.remote_refs(str(team.repo), "/remote", ("refs/heads/zone/2.x/app",)) == {
                "refs/heads/zone/2.x/app": moved}
            assert record.call_count == record_count and tuple(stored["one"]) == results_before
            assert not report_join.called and not report_test.called and not report_verified.called and not close.called
            assert team.wo("one") == rec and ports.files.exists(trees["one"])
            assert "proof-unavailable" not in capsys.readouterr().err
            return
        if case in ("readback-interrupted", "readback-result-interrupted"):
            rec = team.wo("one")
            readback_receipt = rec["push_readback"].copy()
            pending_ids = rec["pending_close_ids"].copy()
            assert "verified_close" not in rec
            assert len(pending_ids) == 2 and pending_ids[0] == stored["one"][0].id
            assert pending_ids[0] != pending_ids[1]
            assert [result.id for result in stored["one"]] == (
                pending_ids if case == "readback-result-interrupted" else pending_ids[:1])
            assert not report_join.called and not report_test.called and not report_verified.called
            assert (prove.call_count, push.call_count, ports.history.remove_folder.call_count) == (1, 1, 0)
            assert not close.called
            test_result = stored["one"][0]
            assert (test_result.name, test_result.revision, test_result.at, test_result.actor) == (
                "zone-test", tip, "2025-01-02T00:00:00Z", "test-performer")
            record_count = record.call_count
            record.side_effect = lambda order, result, **kwargs: stored[order].append(result)
            ports.env["CODETEAM_SESSION"] = "replay-performer"
            monkeypatch.setattr(ports.clock, "now", lambda: 1735948800.0)
            zit.cmd_zit(ports, team, args)
            assert (prove.call_count, push.call_count, ports.history.remove_folder.call_count) == (1, 1, 1)
            assert [result.id for result in stored["one"]] == pending_ids
            new_records = record.call_args_list[record_count:]
            assert [call.args[1].id for call in new_records] == (
                [] if case == "readback-result-interrupted" else pending_ids[1:])
            report_join.assert_called_once_with("one", store=ports.promotion_store, revision=tip, set=None,
                                                at="2025-01-01T00:00:00Z", actor="join-performer")
            report_test.assert_called_once_with("one", store=ports.promotion_store, revision=tip,
                                                at=test_result.at, actor=test_result.actor)
            report_verified.assert_called_once_with("one", store=ports.promotion_store, pushed=tip,
                                                    remote=readback_receipt["sha"], at=readback_receipt["at"],
                                                    actor=readback_receipt["actor"])
            close.assert_called_once()
            assert close.call_args.kwargs["evidence"] == tuple(pending_ids)
            assert not ports.files.exists(team.wo_file("one"))
            assert not ports.files.exists(trees["one"])
            return
        saved = {order: team.wo(order)["verified_close"] for order in orders}
        assert saved["one"]["kind"] == {"saved-close-retry": "removed", "covered-run-fails": "removed",
                                        "saved-close-unreadable-authority": "removed",
                                        "lifecycle-interrupted": "reporting", "multi-lifecycle-interrupted": "reporting",
                                        "same-tip-unprepared-sibling": "reporting", "removal-interrupted": "removing"}[case]
        for order in orders:
            assert (saved[order]["revision"], saved[order]["ref"], saved[order]["sha"]) == (
                tip, "refs/heads/zone/2.x/app", tip)
            assert [result.name for result in stored[order]] == ["zone-test", "push-verified"]
            assert (stored[order][0].at, stored[order][0].actor) == ("2025-01-02T00:00:00Z", "test-performer")
            assert team.wo(order)["push_readback"] == {
                "revision": tip, "ref": "refs/heads/zone/2.x/app", "sha": tip,
                "at": "2025-01-03T00:00:00Z", "actor": "push-performer"}
            assert saved[order]["ids"] == [result.id for result in stored[order]]
            assert ports.files.exists(trees[order]) == (case in (
                "lifecycle-interrupted", "multi-lifecycle-interrupted", "same-tip-unprepared-sibling"))
        assert (prove.call_count, push.call_count, ports.history.remove_folder.call_count) == (
            1, 1, 0 if case in ("lifecycle-interrupted", "multi-lifecycle-interrupted", "same-tip-unprepared-sibling") else 1)
        if case == "same-tip-unprepared-sibling":
            unprepared = team.wo("two")
            del unprepared["verified_close"]
            team.save_wo(unprepared)
        close.reset_mock(side_effect=True)
        record_count = record.call_count
        report_counts = (report_join.call_count, report_test.call_count, report_verified.call_count)
        if case == "saved-close-unreadable-authority":
            ports.feature_policy.order_state = Mock(side_effect=PolicyFault("unreadable-json"))
        if case == "covered-run-fails":
            verified_commit = git.verified_commit
            peeks = []

            def peek(repo, revision):
                if revision != "refs/heads/zone/app":
                    return verified_commit(repo, revision)
                peeks.append(moved if not peeks else tip)
                return peeks[-1]

            git.verified_commit = peek
            prove.return_value = {"exit": 1, "tests": []}
            capsys.readouterr()
        ports.env["CODETEAM_SESSION"] = "replay-performer"
        monkeypatch.setattr(ports.clock, "now", lambda: 1735948800.0)
        actual = None
        try:
            zit.cmd_zit(ports, team, args)
        except SystemExit as exc:
            actual = exc.code
            if case in ("removal-interrupted", "same-tip-unprepared-sibling"):
                assert exc.rule == "proof-unavailable"
            if case == "covered-run-fails":
                assert getattr(exc, "rule", None) != "proof-unavailable"
        assert actual == exit_code
        if case == "covered-run-fails":
            assert peeks[:3] == [moved, tip, tip]
            assert prove.call_count == 2
            assert push.call_count == 1
            assert ports.history.remove_folder.call_count == 1
            assert record.call_count == record_count
            close.assert_called_once()
            assert close.call_args.kwargs["evidence"] == tuple(saved["one"]["ids"])
            assert "zit app: FAIL" in capsys.readouterr().out
            return
        if case == "same-tip-unprepared-sibling":
            assert (prove.call_count, push.call_count, ports.history.remove_folder.call_count) == (1, 1, 1)
            assert ports.history.remove_folder.call_args.args[1] == "one"
            assert record.call_count == record_count
            close.assert_called_once()
            assert close.call_args.args == ("one",)
            assert close.call_args.kwargs["evidence"] == tuple(saved["one"]["ids"])
            assert not ports.files.exists(team.wo_file("one"))
            assert not ports.files.exists(trees["one"])
            assert team.wo("two") == unprepared
            assert ports.files.exists(trees["two"])
            output = capsys.readouterr()
            assert "two" in output.out + output.err
            return
        assert (prove.call_count, push.call_count, ports.history.remove_folder.call_count) == (1, 1, len(orders))
        assert {call.args[1] for call in ports.history.remove_folder.call_args_list} == set(orders)
        assert all(len(stored[order]) == 2 for order in orders)
        if case == "saved-close-unreadable-authority":
            ports.feature_policy.order_state.assert_called()
            assert (report_join.call_count, report_test.call_count, report_verified.call_count) == report_counts
            close.assert_not_called()
            assert team.wo("one")["verified_close"] == saved["one"]
            return
        if case != "removal-interrupted":
            assert report_join.call_count == report_test.call_count == report_verified.call_count == len(orders)
            assert close.call_count == len(orders)
            closes = {call.args[0]: call.kwargs for call in close.call_args_list}
            for order in orders:
                report_join.assert_any_call(order, store=ports.promotion_store, revision=tip, set=None,
                                            at="2025-01-01T00:00:00Z", actor="join-performer")
                report_test.assert_any_call(order, store=ports.promotion_store, revision=tip,
                                            at=stored[order][0].at, actor=stored[order][0].actor)
                report_verified.assert_any_call(order, store=ports.promotion_store, pushed=tip, remote=tip,
                                                at="2025-01-03T00:00:00Z", actor="push-performer")
                assert closes[order]["evidence"] == tuple(saved[order]["ids"])
                disposition = closes[order]["disposition"]
                assert (disposition.kind, disposition.error, tuple(disposition.kept)) == ("removed", "", ())
                assert not ports.files.exists(team.wo_file(order))
        else:
            close.assert_not_called()
            assert team.wo("one")["verified_close"] == saved["one"]
            assert not ports.files.exists(trees["one"])
            assert "proof" in capsys.readouterr().err.lower()
        return
    if case == "carried":
        team.log({"zit": "zone/app", "commit": tip, "passed": True})
    actual = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as exc:
        actual = exc.code
    assert actual == exit_code
    ref = "refs/heads/zone/2.x/app"
    assert git.remote_refs(str(team.repo), "/remote", (ref,)) == (
        {ref: moved if case in ("moved", "jin-moved") else tip} if landed else {})
    if case in ("moved", "jin-moved"):
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        rows = [row for row in rows if row.get("zit") == "zone/app"]
        assert [row["commit"] for row in rows] == [tip, moved]
        if case == "moved":
            assert [row["passed"] for row in rows] == [True, True]
        else:
            assert [row["result_ids"] for row in rows] == [[], []]
        assert f"zit app: the zone moved to {moved} during the run; the next run starts on it" in capsys.readouterr().out
