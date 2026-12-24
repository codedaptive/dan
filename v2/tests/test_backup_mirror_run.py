# codechi:test zut
import json

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.scheduler.mirror_job import MirrorJob
from dan.scheduler.mirror_run import mirror_run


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
