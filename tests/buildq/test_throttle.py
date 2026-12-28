# codechi:test zut
import pytest

from dan.buildq.watchdog.throttle import throttle
from dan.model.process import Result


@pytest.mark.parametrize("duration, locked, load, expected, ps_expected, renice_expected", [
    pytest.param(0, False, 8.0, [201], True, [("renice", "-n", "15", "-p", "201")], id="own-target"),
    pytest.param(6, False, 8.0, [], True, [], id="ps-timeout"),
    pytest.param(0, True, 8.0, [], False, [], id="lock-held"),
    pytest.param(0, False, 7.9, [], False, [], id="load-below-cores"),
])
def test_throttle(ports, tmp_path, monkeypatch, duration, locked, load, expected, ps_expected, renice_expected):
    queue = tmp_path / "queue"
    ports.env["CODETEAM_QUEUE_DIR"] = str(queue)
    ports.files.ensure_folder(queue)
    calls = []
    run = ports.proc.run

    def record(argv, **kwargs):
        calls.append((tuple(argv), kwargs.get("timeout")))
        return run(argv, **kwargs)

    monkeypatch.setattr(ports.proc, "run", record)
    ports.proc.programs["ps"] = lambda call: (duration, Result(
        0, b"201 0 1234 swift-frontend\n202 0 4321 cargo\n203 15 1234 rustc\n204 0 1234 python\n"))
    ports.proc.programs["renice"] = lambda call: (0, Result(0))
    token = ports.files.lock(queue / "throttle.lock", timeout=0) if locked else None
    if locked:
        assert token is not None
    try:
        assert throttle(ports, cores=8, load=load) == expected
    finally:
        if token is not None:
            ports.files.unlock(token)
    ps_calls = [(argv, timeout) for argv, timeout in calls if argv[0] == "ps"]
    assert ps_calls == ([(('ps', '-axo', 'pid=,ni=,uid=,comm='), 5.0)] if ps_expected else [])
    assert [argv for argv, _ in calls if argv[0] == "renice"] == renice_expected
    assert all(timeout == 5.0 for argv, timeout in calls if argv[0] == "renice")
