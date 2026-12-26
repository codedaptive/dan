# codechi:test zut
import json

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.scheduler.mirror_job import MirrorJob
from dan.scheduler.mirror_run import mirror_run

R = "https://user:token@host/x?access_token=y"


@pytest.mark.parametrize("refs,missing,pushes,sweep,manifest,budget,expected_calls,success,record,faults,lines", [
    pytest.param(("a:a", "b:b"), (), [(9, 0), (0, 0), (0, 0)], (0, 0), "/m", 20,
                 ["verify a", "verify b", "push a:a b:b", "push a:a", "push b:b", "sweep"], True, True, 1,
                 ["backup: the push of 2 branches failed; pushing each on its own"], id="a-hanging-push-killed-at-deadline"),
    pytest.param(("a:a", "b:b", "c:c"), (), [(0, 1), (9, 0), (9, 0)], (0, 0), "/m", 3,
                 ["verify a", "verify b", "verify c", "push a:a b:b c:c", "push a:a", "push b:b"], False, False, 1,
                 ["backup: the push of 3 branches failed; pushing each on its own", "backup: not pushed: a", "backup: not pushed: b"], id="fallback-stopped-by-budget"),
    pytest.param(("a:a",), (), [(9, 0)], (0, 0), "/m", 20,
                 ["verify a", "push a:a", "sweep"], False, False, 1, [], id="success-unchanged-on-hang"),
    pytest.param(("a:a", "b:b"), (), [(0, 1), (0, 0), (0, 1)], (0, 0), "/m", 20,
                 ["verify a", "verify b", "push a:a b:b", "push a:a", "push b:b", "sweep"], False, False, 0,
                 ["backup: the push of 2 branches failed; pushing each on its own", "backup: not pushed: b"], id="success-unchanged-on-partial-fallback"),
    pytest.param(("a:a", "b:b"), (), [(0, 0)], (0, 1), "/m", 20,
                 ["verify a", "verify b", "push a:a b:b", "sweep"], True, True, 0, [], id="success-written-on-full-push"),
    pytest.param(("a:a", "b:b"), (), [(9, 0), (9, 0), (9, 0)], (9, 0), "/m", 20,
                 ["verify a", "verify b", "push a:a b:b", "push a:a", "push b:b", "sweep"], False, False, 1,
                 ["backup: the push of 2 branches failed; pushing each on its own", "backup: not pushed: a", "backup: not pushed: b"], id="one-overrun-line"),
    pytest.param(("a:a", "gone:gone", "b:b"), ("gone",), [(0, 0)], (0, 0), "/m", 20,
                 ["verify a", "verify gone", "verify b", "push a:a b:b", "sweep"], True, True, 0, [], id="branch-gone-dropped"),
    pytest.param(("gone:gone",), ("gone",), [], (0, 0), "/m", 20,
                 ["verify gone", "sweep"], False, False, 0, [], id="all-gone-only-sweep"),
    pytest.param(("a:a", "refused:refused", "b:b"), (), [(0, 1), (0, 0), (0, 1), (0, 0)], (0, 0), "/m", 20,
                 ["verify a", "verify refused", "verify b", "push a:a refused:refused b:b", "push a:a", "push refused:refused", "push b:b", "sweep"], False, False, 0,
                 ["backup: the push of 3 branches failed; pushing each on its own", "backup: not pushed: refused"], id="refused-holds-back-only-itself"),
    pytest.param(("a:a",), (), [(0, 1)], (0, 0), "/m", 20,
                 ["verify a", "push a:a", "sweep"], False, False, 0, [], id="sweep-after-failed-push"),
    pytest.param(("a:a",), (), [(0, 0)], (0, 0), "", 20,
                 ["verify a", "push a:a"], True, True, 0, [], id="no-manifest-no-sweep"),
    pytest.param(("a:a", "b:b"), (), [(0, 0)], (0, 0), "/m", 20,
                 ["verify a", "verify b", "push a:a b:b", "sweep"], True, True, 0, [], id="whole-push-not-repeated"),
])
def test_mirror_run(refs, missing, pushes, sweep, manifest, budget, expected_calls, success, record, faults, lines):
    clock = FakeClock(100)
    files = FakeFiles("/work", clock=clock)
    files.write("/work/record", '{"old": true}')
    proc = FakeProc(clock, files=files)
    calls, output = [], []
    results = iter(pushes)

    def git(request):
        argv = request.argv
        assert argv[:3] == ("git", "-C", "/repo")
        if argv[3] == "rev-parse":
            assert argv[4:6] == ("-q", "--verify")
            calls.append("verify " + argv[6])
            return 0, Result(int(argv[6] in missing))
        assert argv[3:6] == ("push", "--force", "origin")
        calls.append("push " + " ".join(argv[6:]))
        duration, rc = next(results)
        return duration, Result(rc)

    def run_sweep(request):
        assert request.argv == ("/v1", "sweep-branches", "/m")
        calls.append("sweep")
        return sweep[0], Result(sweep[1])

    proc.programs.update({"git": git, "/v1": run_sweep})
    job = MirrorJob("/repo", "origin", refs, "/v1", manifest, 2, budget,
                    "/work/record", "/work/faults", "/work")
    assert mirror_run(proc, files, clock, job, output.append) is success
    assert calls == expected_calls
    assert output == lines
    value = json.loads(files.read_text("/work/record"))
    if record:
        assert value == {"started": 100, "succeeded": clock.now()}
    else:
        assert value == {"old": True}
    fault_lines = files.read_text("/work/faults").splitlines() if files.exists("/work/faults") else []
    assert len(fault_lines) == faults
    assert all("mirror-overrun" in line and "codeteam2" in line for line in fault_lines)


@pytest.mark.parametrize("rc, output_bytes, expected", [
    pytest.param(1, b"fatal: unable to access 'https://user:token@host/x.git/': The requested URL returned error: 403\n",
                 "fatal: unable to access 'https://host/x.git/': The requested URL returned error: 403",
                 id="failed-push-userinfo"),
    pytest.param(0, b"To https://user:token@host/x.git\n + 1111111...2222222 a -> a (forced update)\n",
                 "To https://host/x.git", id="pushed-userinfo"),
    pytest.param(1, ("fatal: unable to access '" + R + "/': The requested URL returned error: 403\n").encode(),
                 "fatal: unable to access 'https://host/x': The requested URL returned error: 403",
                 id="failed-push-query"),
])
def test_mirror_run_push_output(rc, output_bytes, expected):
    clock = FakeClock(100)
    files = FakeFiles("/work", clock=clock)
    proc = FakeProc(clock, files=files)
    out = []

    def git(request):
        if request.argv[3] == "rev-parse":
            return 0, Result(0)
        assert request.argv == ("git", "-C", "/repo", "push", "--force", R, "a:a")
        return 0, Result(rc, b"", output_bytes)

    proc.programs["git"] = git
    job = MirrorJob("/repo", R, ("a:a",), "/v1", "", 2, 20, "/work/record", "/work/faults", "/work")
    mirror_run(proc, files, clock, job, out.append)
    assert expected in out
    assert all(secret not in line for line in out for secret in ("user:", "token", "access_token"))


@pytest.mark.parametrize("duration,rc", [
    pytest.param(0, 0, id="sweep-success"),
    pytest.param(0, 1, id="sweep-failed"),
    pytest.param(9, 0, id="sweep-killed"),
])
def test_mirror_run_sweep_output(duration, rc):
    clock = FakeClock(100)
    files = FakeFiles("/work", clock=clock)
    proc = FakeProc(clock, files=files)
    out = []

    def git(request):
        return 0, Result(0)

    def sweep(request):
        assert request.argv == ("/v1", "sweep-branches", "/m")
        return duration, Result(rc, ("fatal: unable to access '" + R + "/': The requested URL returned error: 403\n").encode())

    proc.programs.update({"git": git, "/v1": sweep})
    job = MirrorJob("/repo", "origin", ("a:a",), "/v1", "/m", 2, 20,
                    "/work/record", "/work/faults", "/work")
    mirror_run(proc, files, clock, job, out.append)
    assert "fatal: unable to access 'https://host/x': The requested URL returned error: 403" in out
    assert all(secret not in line for line in out for secret in ("user:", "token", "access_token"))
