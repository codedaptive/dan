# codechi:test zit
import pytest

from dan.model.process import Result
from dan.paths.walls import Walls
from dan.runtime.doors.push_lane import PushLane


@pytest.mark.parametrize("case,error,called", [
    ("clean", None, 1),
    ("dirty", "/tree has uncommitted changes; commit them first", 0),
    ("empty", "nothing to push: the lane has no commits beyond develop", 0),
    ("walls", "walls", 0),
    ("record-refused", "record refused", 1),
    ("moved", "feature f1 has moved on to integration; push this work under a new feature name", 1),
    ("lab", None, 1),
    ("no-record", None, 0),
], ids=["clean", "dirty", "empty", "walls", "record-refused", "moved", "lab", "no-record"])
def test_push_checks(runtime_session, case, error, called):
    from dan.runtime.doors.push_checks import push_checks

    ports = runtime_session.ports
    lanes = {"cli": {"path": "cli"}, "web": {"path": "web"}}
    ports.wall_reader = lambda: lambda **kw: Walls("cli", "cli", (), lanes, {}, ("private",))
    calls = []
    def git(request):
        args = request.argv[3:]
        if args[0] == "status":
            result = b" M a" if case == "dirty" else b""
        elif args[0] == "rev-list":
            result = b"0" if case == "empty" else b"1"
        elif args[0] == "merge-base":
            result = b"base"
        else:
            assert args[0] == "diff"
            result = b"web/file\0private/file\0" if case == "walls" else b"cli/file\0"
        return 0, Result(0, result)
    ports.proc.programs["git"] = git
    def record():
        calls.append("record")
        if case == "record-refused":
            raise SystemExit("record refused")
    team = {"lanes": lanes, "features": {"f1": {"state": "integration" if case in ("moved", "lab") else "lanes"}}}
    args = (ports, PushLane("/tree", "develop", "cli", "f1"), team, "/team.json", "/team.toml", "Orc",
            case == "lab", None if case == "no-record" else record)
    if error:
        with pytest.raises(SystemExit) as exc:
            push_checks(*args)
        if error == "walls":
            error = ("push-up refused: lane cli changes paths outside its walls (ruling R-3):\n"
                     "  web/file: web\n  private/file: orchestrator (Orc)\n"
                     "Nothing was pushed. Take those changes off the lane (there is no override). A change another "
                     "lane or the orchestrator owns goes to Orc as one NOTE naming the files.")
        assert str(exc.value) == error
    else:
        assert push_checks(*args) is None
    assert len(calls) == called


@pytest.mark.parametrize("untested,sha", [(None, "abc123456789"), ("  no   tests\nneeded ", "abc123456789"),
                                         (None, None)], ids=["success", "untested", "target-moved"])
def test_push_squash(runtime_session, untested, sha):
    from dan.runtime.doors.push_squash import push_squash

    calls, messages = [], []
    def git(request):
        args = request.argv[3:]
        calls.append(args)
        if args[0] == "log" and args[1] == "develop":
            result = b""
        elif args[0] == "log" and "--format=%s" in args:
            result = b"First change\nSecond change\n"
        elif args[0] == "log":
            result = b"Port-tests: passed\nFeature: ignored\n"
        else:
            assert args == ("merge", "--no-edit", "-q", "develop")
            result = b""
        return 0, Result(0, result)
    runtime_session.ports.proc.programs["git"] = git
    def onto(message):
        messages.append(message)
        return sha
    args = (runtime_session.ports, PushLane("/tree", "develop", "cli", "f1"), "Ship", untested, onto, "codeteam pull-down")
    if sha is None:
        with pytest.raises(SystemExit) as exc:
            push_squash(*args)
        assert str(exc.value) == "develop has moved since your last pull-down. Run:\n  codeteam pull-down cli"
        assert not any(call[0] == "merge" for call in calls)
    else:
        assert push_squash(*args) == "abc123456789"
        assert calls[-1] == ("merge", "--no-edit", "-q", "develop")
    assert messages == ["Ship\n\nSquashes:\nFirst change\nSecond change\n\nFeature: f1\nLane: cli\n"
                        + ("Untested: no tests needed\n" if untested else "") + "Port-tests: passed\n"]
