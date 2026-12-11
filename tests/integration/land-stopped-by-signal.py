#!/opt/homebrew/bin/python3 -u
"""The cmd_land interface restores its handler and runs finally blocks on real signals."""
import io
import os
import signal
from contextlib import redirect_stderr
from types import SimpleNamespace
from unittest.mock import patch

import pytest


@pytest.mark.parametrize("name,code", [("SIGTERM", 143), ("SIGHUP", 129)])
def test_stopped_land(name, code, stopped_land):
    land, team = stopped_land
    sig = getattr(signal, name)
    before, ran = signal.getsignal(sig), []

    def stopped_mid_check(team_, args, names):
        try:
            os.kill(os.getpid(), sig)
            land.time.sleep(5)
        finally:
            ran.append("finally")

    args = SimpleNamespace(wo="one", with_=["two"], untested=False)
    with patch.object(land, "check_and_queue", side_effect=stopped_mid_check), \
            redirect_stderr(io.StringIO()) as err, pytest.raises(SystemExit) as exc:
        land.cmd_land(team, args)
    assert (exc.value.code, ran) == (code, ["finally"])
    assert f"stopped ({name})" in err.getvalue()
    assert signal.getsignal(sig) is before


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
