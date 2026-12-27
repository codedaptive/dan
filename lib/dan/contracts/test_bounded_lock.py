# codechi:test zit
import errno
import json
import tomllib
from pathlib import Path

import pytest

from dan.failures.bounded_lock import bounded_lock
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import FileError


@pytest.mark.parametrize("case", ["free", "held_then_released", "free_truncate", "truncate_without_follow"])
def test_bounded_lock(files, lock_clock, record_folder, wait_clock, case):
    _, call_later = wait_clock
    path = record_folder / "lock"
    log = record_folder / "faults" / "tool-faults.log"
    if case == "truncate_without_follow":
        with pytest.raises(ValueError):
            with bounded_lock(files, lock_clock, path, log=log, bound=1, truncate=True, follow=False):
                pass
        return
    options = {
        "free": {"bound": 1},
        "held_then_released": {"bound": 5},
        "free_truncate": {"bound": 1, "truncate": True},
    }[case]
    if case == "free_truncate":
        files.write_text(path, "stale\n")
    if case == "held_then_released":
        holder = files.lock(path)
        assert holder is not None
        call_later(0.05, lambda: files.unlock(holder))

    with bounded_lock(files, lock_clock, path, log=log, **options) as token:
        assert isinstance(token, int)
        assert files.lock(path, timeout=0) is None
        if case == "free_truncate":
            assert files.read_text(path) == ""
        assert not files.exists(log)

    token = files.lock(path, timeout=0)
    assert token is not None
    files.unlock(token)


@pytest.mark.parametrize("case", [
    "held_past_bound", "default_bound", "fault_log_held", "past_bound_truncate", "past_bound_log_fails",
])
def test_bounded_lock_past_bound(request, files, lock_clock, record_folder, wait_clock, case):
    memory = request.node.callspec.params["files"] == "memory"
    if case == "default_bound" and not memory:
        pytest.skip("default bound uses the fake clock")
    monotonic, call_later = wait_clock
    path = record_folder / "lock"
    log = record_folder / "faults" / "tool-faults.log"
    if case == "past_bound_log_fails":
        files.write_text(record_folder / "faults", "not a folder\n")
    options = {
        "held_past_bound": {"bound": 0.05},
        "default_bound": {},
        "fault_log_held": {"bound": 0.05},
        "past_bound_truncate": {"bound": 0.05, "truncate": True},
        "past_bound_log_fails": {"bound": 0.05},
    }[case]
    bound = 1800 if case == "default_bound" else 0.05
    log_released = []
    if case == "fault_log_held":
        files.ensure_folder(log.parent)
        log_holder = files.lock(log)
        assert log_holder is not None

        def release_log():
            log_released.append(True)
            files.unlock(log_holder)

        call_later(1.0, release_log)
    holder = files.lock(path)
    assert holder is not None
    files.write_locked(holder, '{"pid": 4242}')
    body_ran = []
    t0 = monotonic()
    with pytest.raises(FileError) as error:
        with bounded_lock(files, lock_clock, path, log=log, **options):
            body_ran.append(True)
    waited = monotonic() - t0
    assert error.value.errno == errno.ETIMEDOUT
    assert error.value.filename == str(path)
    assert body_ran == []
    assert log_released == []
    assert files.lock(path, timeout=0) is None
    if case == "past_bound_truncate":
        assert files.read_text(path) == '{"pid": 4242}'
    files.unlock(holder)
    token = files.lock(path, timeout=1)
    assert token is not None
    files.unlock(token)
    if case == "past_bound_log_fails":
        assert not files.exists(log)
    else:
        lines = files.read_text(log).splitlines()
        assert len(lines) == 1
        record = parse_fault_line(lines[0])
        assert record is not None
        assert record.tool == "ccdan"
        assert record.version == tomllib.loads(
            (Path(__file__).resolve().parents[3] / "pyproject.toml").read_text(encoding="utf-8")
        )["project"]["version"]
        assert record.reason == "lock-wait"
        if case == "fault_log_held":
            assert json.loads(lines[0])["detail"] == "unlocked"
        else:
            assert "detail" not in json.loads(lines[0])
        assert record.folder == f"{path} pid 4242"
        assert bound / 60 <= record.minutes_lost <= waited / 60
        if memory:
            assert record.minutes_lost == (30.0 if case == "default_bound" else 0.0008333333333333334)
    if memory:
        assert waited == bound
