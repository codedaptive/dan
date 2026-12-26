# codechi:test zit
import json
import shutil
import subprocess
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import FakeJin
from dan.landing.review import ended
from dan.model.errors import JjError, ProcessError
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.program import landing_commands as landing_commands_module
from dan.program.landing_commands import commands
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case
from real_requests import real_request


@pytest.fixture
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, ended, "cmd_join", "git", "live_cwd_pid", "now", "remove_request_tree",
            "retire_request", "tool_check", "tool_version", "uncommitted")


@pytest.mark.usefixtures("isolate_jobs")
@pytest.mark.parametrize("rebased,boundary", [(True, "new"), (False, "old")],
                         ids=["rebased", "jin-could-not-answer"])
def test_rebased_join_keeps_new_zone_boundary(shared_files, capsys, monkeypatch, rebased, boundary):
    team, ports = review_case(shared_files)
    rec = {"wo": "work", "tree": str(team.root / "work"), "bookmark": "zone/a", "zone_boundary": "old"}
    team.save_wo(rec)
    head = ["before"]

    def git(call):
        assert call.argv in (("git", "rev-parse", "HEAD"), ("git", "rev-parse", "zone/a"))
        assert call.cwd == rec["tree"]
        return 0, Result(0, (head[0] if call.argv[-1] == "HEAD" else "zone-tip").encode())

    def join(ports, team, args):
        assert args.wo == "work"
        if rebased:
            head[0] = "after"
            team.save_wo(dict(rec, zone_boundary="new"))
        else:
            print("jin could not answer")
        raise SystemExit(3)

    ports.proc.programs["git"] = git
    ports.try_exclusive = Mock()
    ports.zit_lock = Mock(return_value=nullcontext())
    ports.tool_version = Mock(return_value="v1")
    monkeypatch.setattr(ended, "tool_check", Mock(return_value=0))
    monkeypatch.setattr(ended, "cmd_join", join)
    ended._finish_ended_folders_join(team, rec, ports=ports)
    expected = {"wo": "work", "tree": str(team.root / "work"), "bookmark": "zone/a", "zone_boundary": boundary}
    if rebased:
        expected["finish_moved"] = ports.now()
    assert team.wo("work") == expected
    output = capsys.readouterr().out
    assert "work" in output
    if not rebased:
        assert "tool fault" in output


@pytest.mark.usefixtures("isolate_jobs")
@pytest.mark.parametrize("reason", ["locked", "failed", "pass"])
def test_ended_join_probes_before_check_and_only_joins_a_pass(shared_files, reason, capsys):
    team, ports = review_case(shared_files)
    rec = dict(wo="w", tree=str(team.repo), bookmark="zone/app")
    team.save_wo(rec)
    ports.try_exclusive = Mock()
    ports.zit_lock = Mock(return_value=nullcontext(), side_effect=BlockingIOError if reason == "locked" else None)
    ports.tool_check = Mock(return_value=1 if reason == "failed" else 0)
    ports.tool_version = Mock(return_value="v1")
    ports.cmd_join = Mock()
    ports.git = Mock(side_effect=lambda tree, *args: Mock(stdout={"HEAD": "head\n", "zone/app": "zone\n"}[args[1]]))
    ended._finish_ended_folders_join(team, rec, ports=ports)
    ports.zit_lock.assert_called_once_with(team.repo, "zone/app", lock=ports.try_exclusive)
    expected = dict(rec)
    if reason == "failed":
        expected["known_failure"] = {"exit": 1, "step": "tool-check", "head": "head", "zone_tip": "zone", "tool": "v1"}
    assert team.wo("w") == expected
    assert ports.tool_check.called == (reason != "locked")
    assert ports.cmd_join.called == (reason == "pass")
    output = capsys.readouterr().out
    if reason == "failed":
        assert "kept w: tool-check exit 1" in output
    else:
        assert not output


@pytest.mark.usefixtures("isolate_jobs")
@pytest.mark.parametrize("case,step,code,head,tip,tool,calls", [
    ("unchanged", "join", 1, "head-1", "zone-1", "v1", 1),
    ("head", "join", 1, "head-2", "zone-1", "v1", 2),
    ("zone-tip", "join", 1, "head-1", "zone-2", "v1", 2),
    ("tool", "join", 1, "head-1", "zone-1", "v2", 2),
    ("tool-check", "tool-check", 5, "head-1", "zone-1", "v1", 1),
    ("join-exit-5", "join", 5, "head-1", "zone-1", "v1", 1),
    ("join-clean-failed", "join", 8, "head-1", "zone-1", "v1", 1),
    ("unreadable-tool", "join", 1, "head-1", "zone-1", None, 2),
    ("explicit-retry", "tool-check", 5, "head-1", "zone-1", "v1", 2),
    ("explicit-retry-join", "join", 1, "head-1", "zone-1", "v1", 2),
], ids=["unchanged", "head", "zone-tip", "tool", "tool-check", "join-exit-5", "join-clean-failed", "unreadable-tool",
        "explicit-retry", "explicit-retry-join"])
def test_ended_join_retries_only_when_failure_inputs_change(shared_files, capsys, monkeypatch, case, step, code, head, tip, tool, calls):
    team, ports = review_case(shared_files)
    rec = dict(wo="w", workspace="rwt-w", tree=str(team.repo), zone="app", bookmark="zone/app",
               cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    values = {"HEAD": "head-1", "zone/app": "zone-1", "tool": None if case == "unreadable-tool" else "v1"}
    ports.git_history = Mock(symbolic_ref=Mock(return_value="refs/heads/req/app/rwt-w"))
    ports.live_cwd_pid = Mock(return_value=None)
    ports.uncommitted = Mock(return_value=False)
    ports.git = Mock(side_effect=lambda tree, *args: Mock(stdout=values[args[1]] if args[0] == "rev-parse" else "commit"))
    ports.try_exclusive = Mock()
    ports.zit_lock = Mock(return_value=nullcontext())
    ports.tool_version = Mock(side_effect=lambda team, tree: values["tool"])
    ports.tool_check = Mock(return_value=code if step == "tool-check" else 0)
    ports.cmd_join = Mock(side_effect=SystemExit(code))

    ended._finish_ended_folders_finish(team, rec, ports=ports)
    first = capsys.readouterr().out
    if case == "join-clean-failed":
        assert "known_failure" not in team.wo("w")
        assert "finish_moved" not in team.wo("w")
        assert "kept w" not in first
        ports.cmd_join.assert_called_once()
        return
    initial = {"exit": code, "step": step, "head": "head-1", "zone_tip": "zone-1",
               "tool": None if case == "unreadable-tool" else "v1"}
    assert team.wo("w")["known_failure"] == initial
    if case in ("explicit-retry", "explicit-retry-join"):
        args = SimpleNamespace(wo="w")
        command = Mock(side_effect=lambda ports, team, args: team.wo(args.wo)["known_failure"])
        monkeypatch.setattr(landing_commands_module, "cmd_tool_check" if step == "tool-check" else "cmd_join", command)
        ports.term_handlers = Mock(return_value=nullcontext())
        assert commands(ports)[step](team, args) == dict(initial, retried=ports.now())
        command.assert_called_once_with(ports, team, args)
        assert team.wo("w")["known_failure"] == dict(initial, retried=ports.now())
    values.update({"HEAD": head, "zone/app": tip, "tool": tool})
    ended._finish_ended_folders_finish(team, team.wo("w"), ports=ports)
    second = capsys.readouterr().out

    assert ports.tool_check.call_count == calls
    assert ports.cmd_join.call_count == (calls if step == "join" else 0)
    assert f"{step} exit {code}" in first
    assert team.wo("w")["known_failure"] == {
        "exit": code, "step": step, "head": head, "zone_tip": tip, "tool": tool,
    }
    if calls == 1:
        assert len(second.splitlines()) == 1
        assert all(token in second for token in (f"{step} exit {code}", "head-1", "zone-1", "not retried"))
    else:
        assert f"{step} exit {code}" in second


@pytest.mark.parametrize("case", ["other-branch", "detached", "replaced-live", "replaced-landed", "replaced-retired"])
def test_ended_keeps_foreign_or_replaced_folders(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    (tree / "app/own.txt").write_text("own work\n")
    wuji.save(tree, ("app/own.txt",), "own work")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    expected_ref = "refs/heads/req/app/rwt-R"
    if case == "other-branch":
        git(tree, "switch", "-c", "foreign")
        token = "refs/heads/foreign"
    elif case == "detached":
        git(tree, "checkout", "--detach")
        token = "detached"
    else:
        suffix = case.removeprefix("replaced-")
        token = "new" + ("" if suffix == "live" else f".{suffix}") + ".json"
        (team.dir / "wo" / token).write_text(json.dumps(dict(rec, wo="new", cut="2021-01-01T00:00:00+00:00")))
    team.notify = Mock()
    ended._finish_ended_folders_finish(team, rec, ports=ports)
    first = capsys.readouterr().out.splitlines()
    ended._finish_ended_folders_finish(team, team.wo("R"), ports=ports)
    second = capsys.readouterr().out.splitlines()
    assert tree.exists() and team.wo_file("R").exists()
    assert len(first) == len(second) == 1
    for line in (first[0], second[0]):
        assert line.startswith("kept R: ") and token in line
        if case in ("other-branch", "detached"):
            assert expected_ref in line
    team.notify.assert_called_once()
    target, kind, text = team.notify.call_args.args
    assert (target, kind) == ("Coord-app", "NOTE")
    assert "R" in text and token in text
    if case in ("other-branch", "detached"):
        assert expected_ref in text


@pytest.mark.parametrize("case,ref", [
    ("zone", "refs/heads/zone/app"),
    ("request-branch", "refs/heads/req/app/rwt-other"),
    ("dropped", "refs/wuji/dropped/app/old/branch"),
], ids=["zone", "request-branch", "dropped"])
def test_ended_removes_fully_carried_folders(tmp_path, monkeypatch, capsys, case, ref):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    (tree / "app/own.txt").write_text("own work\n")
    wuji.save(tree, ("app/own.txt",), "own work")
    own = git(tree, "rev-parse", "HEAD")
    copied = git(repo, "commit-tree", git(tree, "rev-parse", "HEAD^{tree}"), "-p", base, "-m", "copied patch")
    git(repo, "update-ref", ref, copied)
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    ended._finish_ended_folders_finish(team, rec, ports=ports)
    output = capsys.readouterr().out
    assert not tree.exists()
    assert not team.wo_file("R").exists()
    retired = json.loads(team.wo_file("R").with_suffix(".retired.json").read_text())
    assert retired["carried"] == {own: ref}
    assert git(repo, "for-each-ref", "--contains", own)
    assert "tool-check" not in output


@pytest.mark.parametrize("case", ["partly-carried"])
def test_ended_joins_uncarried_own_work(tmp_path, monkeypatch, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    (tree / "app/own.txt").write_text("carried work\n")
    wuji.save(tree, ("app/own.txt",), "carried work")
    copied = git(repo, "commit-tree", git(tree, "rev-parse", "HEAD^{tree}"), "-p", base, "-m", "copied patch")
    git(repo, "update-ref", "refs/heads/zone/app", copied)
    (tree / "app/zone.txt").write_text("uncarried work\n")
    wuji.save(tree, ("app/zone.txt",), "uncarried work")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    team.cfg["check_command"] = ["python3", "-c", "print('{\"exit\": 0}')"]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)
    check = Mock(wraps=ended.tool_check)
    join = Mock(wraps=ended.cmd_join)
    monkeypatch.setattr(ended, "tool_check", check)
    monkeypatch.setattr(ended, "cmd_join", join)
    ended._finish_ended_folders_finish(team, rec, ports=ports)
    assert check.call_count == 1
    assert join.call_count == 1


@pytest.mark.parametrize("case", ["resolved"])
def test_ended_pass_never_joins_after_a_conflict(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    team.m["land"]["jin"] = 0
    (tree / "app/own.txt").write_text("request change\n")
    wuji.save(tree, ("app/own.txt",), "request change")
    zone_tree = tmp_path / "zone-app"
    (zone_tree / "app/own.txt").write_text("zone change\n")
    git(zone_tree, "add", "app/own.txt")
    git(zone_tree, "commit", "-m", "zone change")
    zone_tip = git(repo, "rev-parse", "zone/app")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    team.cfg["check_command"] = ["python3", "-c", "print('{\"exit\": 0}')"]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)

    ended._finish_ended_folders_finish(team, rec, ports=ports)
    first_output = capsys.readouterr().out
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert "join exit 2" in first_output
    first = subprocess.run([shutil.which("ccwuji"), "resolve"], cwd=tree, capture_output=True, text=True)
    assert "<<<<<<<" in (tree / "app/own.txt").read_text(), (first.stdout, first.stderr)
    (tree / "app/own.txt").write_text("resolved change\n")
    resolved = subprocess.run([shutil.which("ccwuji"), "resolve"], cwd=tree, capture_output=True, text=True)
    assert resolved.returncode == 0, (resolved.stdout, resolved.stderr)
    assert git(tree, "merge-base", "HEAD", "zone/app") == zone_tip

    ended._finish_ended_folders_finish(team, team.wo("R"), ports=ports)
    second_output = capsys.readouterr().out
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert tree.exists()
    assert "joined" not in team.wo("R")
    assert any(line.startswith("kept R: ") for line in second_output.splitlines())


@pytest.mark.parametrize("case", ["head-moved"])
def test_ended_join_records_no_check_the_head_moved_under(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    team.m["land"]["jin"] = 0
    (tree / "app/own.txt").write_text("request change\n")
    wuji.save(tree, ("app/own.txt",), "request change")
    initial_head = git(tree, "rev-parse", "HEAD")
    zone_tip = git(repo, "rev-parse", "zone/app")
    team.save_wo(dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
                      zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00"))
    team.cfg["check_command"] = ["python3", "-c", (
        "from pathlib import Path; import subprocess; "
        "Path('app/during-check.txt').write_text('new work\\n'); "
        "subprocess.run(['git', 'add', 'app/during-check.txt'], check=True); "
        "subprocess.run(['git', 'commit', '-m', 'during check'], check=True, stdout=subprocess.DEVNULL); "
        "print('{\"exit\": 0}')"
    )]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)
    monkeypatch.setattr(ports.git_history, "sparse_paths", lambda tree: (".",))

    ended._finish_ended_folders_join(team, team.wo("R"), ports=ports)
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert tree.exists()
    head = git(tree, "rev-parse", "HEAD")
    assert head != initial_head
    assert "joined" not in team.wo("R")
    checks = team.dir / "checks" / "R.jsonl"
    assert not checks.exists()
    assert any("HEAD moved" in line and head in line for line in capsys.readouterr().out.splitlines())


@pytest.mark.parametrize("case", ["exit-3-unmoved", "jj-error", "process-error"])
def test_ended_join_tool_fault_is_retried(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    (tree / "app/own.txt").write_text("own work\n")
    wuji.save(tree, ("app/own.txt",), "own work")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"])
    team.save_wo(rec)
    team.cfg["check_command"] = ["python3", "-c", "print('{\"exit\": 0}')"]
    ports.home = tmp_path / "home"
    ports.jin = FakeJin(ports.clock, {}, recorded=False)
    original_run = ports.proc.run
    primed = [False]

    def run(argv, **kwargs):
        if argv[-2:] == ["worktree", "prune"]:
            if case == "jj-error":
                return Result(1, b"", b"git fault")
            primed[0] = True
        elif case == "process-error" and primed[0] and argv[:2] == ["git", "status"]:
            primed[0] = False
            raise ProcessError("process fault")
        return original_run(argv, **kwargs)

    monkeypatch.setattr(ports.proc, "run", run)
    monkeypatch.setattr(ports.git_history, "sparse_paths", lambda tree: (".",))
    join = Mock(wraps=ended.cmd_join)
    monkeypatch.setattr(ended, "cmd_join", join)
    errors = []
    lines = []
    for _ in range(2):
        try:
            ended._finish_ended_folders_join(team, team.wo("R"), ports=ports)
        except (JjError, ProcessError) as error:
            errors.append(error)
        log = fault_log_path(ports.home)
        lines.append(log.read_text().splitlines() if log.exists() else [])
    output = capsys.readouterr().out
    assert not errors
    assert "known_failure" not in team.wo("R")
    assert "finish_moved" not in team.wo("R")
    assert join.call_count == 2
    if case == "exit-3-unmoved":
        assert not lines[0] and not lines[1]
        assert "tool fault" in output
    else:
        assert len(lines[0]) == 1


