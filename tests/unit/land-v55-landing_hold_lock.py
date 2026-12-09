"""The landing hold is exclusive per zone and lasts only for its block."""
import fcntl
import importlib
import sys
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_hold_lock", run=None)


def free(path):
    with open(path, "w") as other:
        try:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        fcntl.flock(other, fcntl.LOCK_UN)
        return True


@pytest.mark.parametrize("raises", [False, True], ids=["normal", "exception"])
def test_landing_hold_lock(tmp_path, raises):
    team = SimpleNamespace(dir=tmp_path)
    try:
        with cl.landing_hold_lock(team, "b"):
            assert not free(tmp_path / "v55-hold-b.lock")
            assert free(tmp_path / "v55-hold-c.lock")
            if raises:
                raise RuntimeError("boom")
    except RuntimeError:
        assert raises
    assert free(tmp_path / "v55-hold-b.lock")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
