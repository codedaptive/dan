# codechi:test zit
"""Temporary child environments and cleanup in the shared files fake."""
from pathlib import Path

import pytest
from dan.zone.lane_run_tmpdir import lane_run_tmpdir


@pytest.fixture
def caller(zone_ports):
    zone_ports.files.ensure_folder("/caller")
    return zone_ports


def test_caller_parent_fresh_environment_and_normal_cleanup(caller):
    environ = {"TMPDIR": "/caller", "HOME": "/home", "OTHER": "value"}
    with lane_run_tmpdir(environ, ports=caller) as result:
        path = result["TMPDIR"]
        assert result == {"TMPDIR": path, "HOME": "/home", "OTHER": "value"}
        assert result is not environ
        assert environ == {"TMPDIR": "/caller", "HOME": "/home", "OTHER": "value"}
        assert path.startswith("/caller/zt-") and caller.files.info(path).is_dir
        caller.files.write_atomic(Path(path) / "child", "content")
    assert not caller.files.exists(path)
    assert environ == {"TMPDIR": "/caller", "HOME": "/home", "OTHER": "value"}


def test_exception_propagates_after_cleanup(caller):
    with pytest.raises(ValueError, match="sentinel"):
        with lane_run_tmpdir({"TMPDIR": "/caller"}, ports=caller) as env:
            path = env["TMPDIR"]
            assert path.startswith("/caller/zt-")
            raise ValueError("sentinel")
    assert not caller.files.exists(path)


def test_home_caller_parent_is_read_from_home(caller):
    caller.env["HOME"] = "/"
    with lane_run_tmpdir({"TMPDIR": "~/caller"}, ports=caller) as result:
        assert result["TMPDIR"].startswith("/caller/zt-")


@pytest.mark.parametrize("environ", [{}, {"TMPDIR": ""}, {"TMPDIR": "/missing"}], ids=["missing", "empty", "not-directory"])
def test_invalid_caller_parent_uses_gettempdir(caller, environ):
    with lane_run_tmpdir(environ, ports=caller) as result:
        path = result["TMPDIR"]
        assert result == {"TMPDIR": path}
        assert path.startswith("/tmp/zt-") and caller.files.info(path).is_dir
    assert not caller.files.exists(path)


def test_cleanup_errors_do_not_mask_child_failure(caller, monkeypatch):
    def failed_remove(path):
        raise PermissionError(path)

    monkeypatch.setattr(caller.files, "discard_folder", failed_remove)
    with pytest.raises(ValueError, match="child"):
        with lane_run_tmpdir({}, ports=caller):
            raise ValueError("child")
