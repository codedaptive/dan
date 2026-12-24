# codechi:test zit
import json
from types import SimpleNamespace

import pytest

from dan.model.process import Result
from dan.paths.walls import Walls
from dan.runtime.doors.push import cmd_push_up
from dan.runtime.doors.push_lane import PushLane

from dan.runtime.doors.post_pushed import post_pushed


@pytest.mark.parametrize("guard,assistants,guard_per,posted", [
    ("Kong", {"Kong": {}}, "push", True),
    ("", {"Kong": {}}, "push", False),
    ("Kong", {}, "push", False),
    ("Kong", {"Kong": {}}, "feature", False),
])
def test_post_pushed(runtime_session, shared_files, team, guard, assistants, guard_per, posted):
    team.guard, team.assistants, team.guard_per = guard, assistants, guard_per
    team.target, team.exchange = "develop", "exchange"
    team.orc_name = lambda: "Orchestrator"
    team.lane_channel = lambda lane: team.root / "channels" / f"{lane}.log"
    team.assistant_channel = lambda name: team.root / "channels" / f"{name}.log"
    team.general = team.root / "channels" / "general.log"
    awaits = team.ledger("web") / "awaits.txt"
    shared_files.ensure_folder(awaits.parent)
    shared_files.write_text(awaits, "other\nfeature-one\n")
    record = {"lanes": {"cli": {}, "web": {}}}

    post_pushed(runtime_session, team, record, "cli", "feature-one", "abc1234567", "Ship it")

    assert shared_files.read_text(team.lane_channel("cli")).strip().split(" | ")[1:] == [
        "Coordinator-cli", "PUSHED Orchestrator", "abc1234567 feature feature-one: Ship it"]
    assert shared_files.read_text(team.general).strip().split(" | ")[1:] == [
        "Coordinator-cli", "PUSHED Orchestrator",
        "cli pushed feature feature-one to develop as abc1234567; lanes waiting on it run pull-down"]
    assert shared_files.read_text(team.lane_channel("web")).strip().split(" | ")[1:] == [
        "Coordinator-cli", "NOTE Coordinator-web", "feature feature-one is on develop: run pull-down"]
    assert shared_files.read_text(awaits) == "other\n"
    channel = team.assistant_channel("Kong")
    assert shared_files.exists(channel) == posted
    if posted:
        assert shared_files.read_text(channel).strip().split(" | ")[1:] == [
            "Coordinator-cli", "REQUEST Kong", "review abc1234567 on exchange: lane cli, feature feature-one: Ship it"]


@pytest.mark.parametrize("case", ["success", "lab", "empty", "walls", "feature-moved", "target-moved"])
def test_cmd_push_up_characterization(runtime_session, shared_files, team, capsys, case):
    ports = runtime_session.ports
    team.target, team.base, team.prefix = "develop", "main", "lane/"
    team.lab, team.repo, team.repo_name = case == "lab", team.root / "repo", "repo"
    team.gate, team.backup = None, False
    team.orc_name = lambda: "Orc"
    team.lane_channel = lambda lane: team.root / "channels" / f"{lane}.log"
    team.assistant_channel = lambda name: team.root / "channels" / f"{name}.log"
    team.general = team.root / "channels" / "general.log"
    team.guard, team.assistants, team.links, team.product = "", {}, [], "demo"
    team.inbox = lambda name: team.root / "inbox" / name
    ports.pid = lambda: 123
    ports.find_tool = lambda name: (f"/bin/{name}", ("PATH", "bin"))
    ports.run = lambda argv, **kw: SimpleNamespace(returncode=0, stdout=f"{argv[0]} version\n", stderr="")
    lanes = {"cli": {"path": "cli"}, "web": {"path": "web"}}
    ports.wall_reader = lambda: lambda **kw: Walls("cli", "cli", (), lanes, {}, ("private",))
    data = {"lanes": lanes, "features": {"f1": {"state": "integration"}}} if case == "feature-moved" else {"lanes": lanes}
    shared_files.write_text(team.team_file, json.dumps(data))
    calls, spawns = [], []
    def git(request):
        args = request.argv[3:]
        calls.append(args)
        responses = {
            ("symbolic-ref", "-q", "--short", "HEAD"): b"lane/cli",
            ("status", "--porcelain", "--untracked-files=no"): b"",
            ("rev-list", "--count", "develop..HEAD"): b"0" if case == "empty" else b"1",
            ("merge-base", "develop", "HEAD"): b"base",
            ("diff", "--no-renames", "--no-ext-diff", "--no-relative", "--name-only", "-z", "base", "HEAD"):
                b"web/file\0private/file\0" if case == "walls" else b"cli/file\0",
            ("log", "develop", "-50", "--format=%H%x00%B%x01", "--fixed-strings", "--grep", "Lane: cli"): b"",
            ("log", "--reverse", "--format=%s", "develop..HEAD"): b"First change\nSecond change\n",
            ("log", "--reverse", "-z", "--format=%(trailers:unfold,only)", "develop..HEAD"): b"Port-tests: passed\n",
            ("merge-base", "--is-ancestor", "develop", "HEAD"): b"",
            ("rev-parse", "develop"): b"old",
            ("rev-parse", "HEAD^{tree}"): b"tree",
            ("rev-parse", "old^{tree}"): b"oldtree",
            ("worktree", "list", "--porcelain"): b"",
            ("update-ref", "refs/heads/develop", "abc123456789", "old"): b"",
            ("merge", "--no-edit", "-q", "develop"): b"",
        }
        if args[0] == "commit-tree":
            return 0, Result(0, b"abc123456789")
        assert args in responses
        return 0, Result(int(case == "target-moved" and args == ("merge-base", "--is-ancestor", "develop", "HEAD")), responses[args])
    ports.proc.programs["git"] = git
    ports.proc.programs["/python"] = lambda request: (spawns.append(request.argv) or 0, Result(0))
    args = SimpleNamespace(lane="cli", feature="f1", message="Ship", untested=None)
    errors = {
        "empty": "nothing to push: the lane has no commits beyond develop",
        "walls": ("push-up refused: lane cli changes paths outside its walls (ruling R-3):\n"
                  "  web/file: web\n  private/file: orchestrator (Orc)\n"
                  "Nothing was pushed. Take those changes off the lane (there is no override). A change another "
                  "lane or the orchestrator owns goes to Orc as one NOTE naming the files."),
        "feature-moved": "feature f1 has moved on to integration; push this work under a new feature name",
        "target-moved": "develop has moved since your last pull-down. Run:\n  codeteam pull-down cli",
    }
    try:
        if case in errors:
            with pytest.raises(SystemExit) as exc:
                cmd_push_up(runtime_session, team, args)
            assert str(exc.value) == errors[case]
            assert not any(c[0] in ("commit-tree", "merge") for c in calls)
            return
        cmd_push_up(runtime_session, team, args)
        assert calls == [
            ("symbolic-ref", "-q", "--short", "HEAD"), ("status", "--porcelain", "--untracked-files=no"),
            ("rev-list", "--count", "develop..HEAD"), ("merge-base", "develop", "HEAD"),
            ("diff", "--no-renames", "--no-ext-diff", "--no-relative", "--name-only", "-z", "base", "HEAD"),
            ("log", "develop", "-50", "--format=%H%x00%B%x01", "--fixed-strings", "--grep", "Lane: cli"),
            ("log", "--reverse", "--format=%s", "develop..HEAD"),
            ("log", "--reverse", "-z", "--format=%(trailers:unfold,only)", "develop..HEAD"),
            ("merge-base", "--is-ancestor", "develop", "HEAD"), ("rev-parse", "develop"),
            ("rev-parse", "HEAD^{tree}"), ("rev-parse", "old^{tree}"),
            ("commit-tree", "tree", "-p", "old", "-m", "Ship\n\nSquashes:\nFirst change\nSecond change\n\nFeature: f1\nLane: cli\nPort-tests: passed\n"),
            ("worktree", "list", "--porcelain"), ("update-ref", "refs/heads/develop", "abc123456789", "old"),
            ("merge", "--no-edit", "-q", "develop"),
        ]
        assert json.loads(shared_files.read_text(team.team_file))["features"]["f1"] == {
            "state": "main" if case == "lab" else "lanes", "lanes": ["cli"], "exchange": ["abc123456789"],
            "tool_versions": [{"commit": "abc123456789", "python3": "/bin/python3 version (/bin/python3)",
                               "git": "/bin/git version (/bin/git)"}]}
        assert shared_files.read_text(team.lane_channel("cli")).strip().split(" | ")[1:] == [
            "Coordinator-cli", "PUSHED Orc", "abc1234567 feature f1: Ship"]
        assert spawns == [("/python", "/tools/bin/codeteam", "sweep-accepted", str(team.manifest), "--lane", "cli")]
        assert capsys.readouterr().out == "pushed feature f1 to develop as abc1234567\n"
    finally:
        runtime_session.release_team_lock()


def test_push_post(runtime_session, shared_files, team, capsys):
    from dan.runtime.doors.push_post import push_post

    team.target, team.exchange = "develop", "exchange"
    team.orc_name = lambda: "Orc"
    team.lane_channel = lambda lane: team.root / "channels" / f"{lane}.log"
    team.assistant_channel = lambda name: team.root / "channels" / f"{name}.log"
    team.general = team.root / "channels" / "general.log"
    team.guard, team.assistants = "", {}
    events = []
    def spawn(request):
        assert shared_files.read_text(team.lane_channel("cli")).strip().split(" | ")[1:] == [
            "Coordinator-cli", "PUSHED Orc", "abc1234567 feature f1: Ship"]
        events.append(request.argv)
        return 0, Result(0)
    runtime_session.ports.proc.programs["/python"] = spawn
    def warm():
        assert events == [("/python", "/tools/bin/codeteam", "sweep-accepted", str(team.manifest), "--lane", "cli")]
        events.append("warm")
    push_post(runtime_session, team, {"lanes": {"cli": {}}}, "cli", "f1", "develop", "abc1234567", "Ship", warm)
    assert events[-1] == "warm"
    assert capsys.readouterr().out == "pushed feature f1 to develop as abc1234567\n"


@pytest.mark.parametrize("needs_record,untested,has_record", [
    (True, None, True), (False, None, False), (True, "no tests", False),
], ids=["required", "disabled", "untested"])
def test_cmd_push_up_sequence(runtime_session, team, monkeypatch, needs_record, untested, has_record):
    from dan.runtime.doors import push

    team.m = {"push_needs_record": needs_record}
    team.target, team.base, team.lab, team.prefix = "develop", "main", False, "lane/"
    team.orc_name = lambda: "Orc"
    data = {"lanes": {"cli": {}}}
    events = []
    def step(name, result=None):
        def call(*args, **kwargs):
            events.append((name, args, kwargs))
            return result
        return call
    monkeypatch.setattr(push, "refuse_if_landing", step("landing"))
    monkeypatch.setattr(push.Records, "load_team", step("load", data))
    monkeypatch.setattr(push, "check_feature", step("feature", "f1"))
    monkeypatch.setattr(push, "lane_worktree", step("worktree", "/tree"))
    monkeypatch.setattr(push, "require_record", step("require"))
    monkeypatch.setattr(push, "squash_onto", step("onto", "abc123456789"))
    monkeypatch.setattr(push, "warm_exchange", step("warm"))
    monkeypatch.setattr(push, "push_checks", step("checks"))
    monkeypatch.setattr(push, "push_squash", step("squash", "abc123456789"))
    monkeypatch.setattr(push.Worktrees, "backup", step("backup"))
    monkeypatch.setattr(push.Lanes, "tool_version", step("version", "v"))
    monkeypatch.setattr(push, "push_record", step("record"))
    monkeypatch.setattr(push.Records, "save_json", step("save"))
    monkeypatch.setattr(push, "push_post", step("post"))
    cmd_push_up(runtime_session, team, SimpleNamespace(lane="cli", feature="f1", message="Ship", untested=untested))
    assert [e[0] for e in events] == ["landing", "load", "feature", "worktree", "checks", "squash", "backup",
                                       "version", "version", "record", "save", "post"]
    checks, squash, record, post = (next(e[1] for e in events if e[0] == name)
                                    for name in ("checks", "squash", "record", "post"))
    assert checks[:7] == (runtime_session.ports, PushLane("/tree", "develop", "cli", "f1"), data,
                          team.team_file, team.manifest, "Orc", False)
    if has_record:
        checks[7]()
        assert events[-1] == ("require", (runtime_session.ports, team, "/tree", "cli"), {})
    else:
        assert checks[7] is None
    assert squash[:4] == (runtime_session.ports, PushLane("/tree", "develop", "cli", "f1"), "Ship", untested)
    squash[4]("msg")
    assert events[-1] == ("onto", (runtime_session.ports, team, "/tree", "develop", "msg"), {})
    assert squash[5] == "codeteam pull-down"
    assert record == (data, "f1", "cli", "abc123456789", {"python3": "v", "git": "v"}, None)
    assert post[:8] == (runtime_session, team, data, "cli", "f1", "develop", "abc1234567", "Ship")
    post[8]()
    assert events[-1] == ("warm", (runtime_session, team, "cli"), {})
