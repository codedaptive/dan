import os
import shlex
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def env(monkeypatch):
    for name in ("CODETEAM_ZONE", "CODETEAM_TEST_GROUP", "GROUP", "ZONE_CHECK", "CODETEAM_OWNS",
                 "CODETEAM_BUILDQ_TICKET", "CODETEAM_LANDING", "ZONE_CHECK_CMD"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_job_submit_refuses_linter_finding(zt, env, patch_zt, tmp_path, capsys):
    linter = tmp_path / "linter"
    linter.write_text("#!/bin/sh\necho 'warning: this looks wrong'\n"
                      "echo '  --> dirty/x.rs:1:1'\nexit 1\n")
    linter.chmod(0o755)
    env.setenv("ZONE_CHECK_CMD", shlex.quote(str(linter)))
    patch_zt("top", lambda: tmp_path)
    patch_zt("record_hit", lambda *args: (None, None, "tree-hash", None, None))
    patch_zt("git_dir", lambda root: tmp_path)
    patch_zt("queue_dir", lambda: tmp_path / "q")
    enqueue = Mock(return_value=("t1", False))
    ensure_runner = Mock()
    run_here = Mock()
    patch_zt("enqueue", enqueue)
    patch_zt("ensure_runner", ensure_runner)
    patch_zt("run_here", run_here)

    rc = zt.cmd_job_submit(["--class", "dev", "--key", "one dirty", "--scope", "dirty",
                            "--cached", "--single", "--", "sh", "-c", "true"])

    assert rc == 5
    output = capsys.readouterr().out
    assert "REFUSED" in output
    assert "warning: this looks wrong" in output
    assert "--> dirty/x.rs:1:1" in output
    enqueue.assert_not_called()
    ensure_runner.assert_not_called()
    run_here.assert_not_called()
    assert not (tmp_path / "q").exists()
