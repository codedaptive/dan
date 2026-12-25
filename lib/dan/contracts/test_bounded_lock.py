# codechi:test zit
import tomllib
from pathlib import Path

import pytest

from dan.failures.bounded_lock import bounded_lock
from dan.failures.parse_fault_line import parse_fault_line


@pytest.mark.parametrize("case", [
    "free", "held_then_released", "held_past_bound", "default_bound",
    "free_truncate", "past_bound_truncate", "past_bound_log_fails", "truncate_without_follow",
])
def test_bounded_lock(request, files, lock_clock, record_folder, wait_clock, case):
    if case == "default_bound" and request.node.callspec.params["files"] != "memory":
        pytest.skip("default bound uses the fake clock")
    _, call_later = wait_clock
    path = record_folder / "lock"
    log = record_folder / "faults" / "tool-faults.log"
    if case == "truncate_without_follow":
        with pytest.raises(ValueError):
            with bounded_lock(files, lock_clock, path, log=log, bound=1, truncate=True, follow=False):
                pass
        return
    if case == "past_bound_log_fails":
        files.write_text(record_folder / "faults", "not a folder\n")
    options = {
        "free": {"bound": 1},
        "held_then_released": {"bound": 5},
        "held_past_bound": {"bound": 0.05},
        "default_bound": {},
        "free_truncate": {"bound": 1, "truncate": True},
        "past_bound_truncate": {"bound": 0.05, "truncate": True},
        "past_bound_log_fails": {"bound": 0.05},
    }[case]
    if case == "free_truncate":
        files.write_text(path, "stale\n")
    holder_at_release = []
    if case not in ("free", "free_truncate"):
        holder = files.lock(path)
        assert holder is not None
        if case != "held_then_released":
            files.write_locked(holder, '{"pid": 4242}')
        delay = {"held_then_released": 0.05, "held_past_bound": 0.2,
                 "default_bound": 1801, "past_bound_truncate": 0.2, "past_bound_log_fails": 0.2}[case]
        def release_holder():
            if case == "past_bound_truncate":
                holder_at_release.append(files.read_text(path))
            files.unlock(holder)

        call_later(delay, release_holder)

    with bounded_lock(files, lock_clock, path, log=log, **options) as token:
        assert isinstance(token, int)
        assert files.lock(path, timeout=0) is None
        if case in ("free_truncate", "past_bound_truncate"):
            assert files.read_text(path) == ""
        if case == "past_bound_truncate":
            assert holder_at_release == ['{"pid": 4242}']
        if case in ("held_past_bound", "default_bound", "past_bound_truncate"):
            lines = files.read_text(log).splitlines()
            assert len(lines) == 1
            record = parse_fault_line(lines[0])
            assert record is not None
            assert record.tool == "ccdan"
            assert record.version == tomllib.loads(
                (Path(__file__).resolve().parents[3] / "pyproject.toml").read_text(encoding="utf-8")
            )["project"]["version"]
            assert record.reason == "lock-wait"
            assert record.folder == f"{path} pid 4242"
            assert record.minutes_lost == (30.0 if case == "default_bound" else 0.0008333333333333334)
        elif case != "past_bound_log_fails":
            assert not files.exists(log)

    token = files.lock(path, timeout=0)
    assert token is not None
    files.unlock(token)
