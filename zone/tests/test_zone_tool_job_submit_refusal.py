import importlib.machinery
import importlib.util
import shlex
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("zone_tool_submit_refusal", str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def env(monkeypatch):
    for name in ("CODETEAM_ZONE", "CODETEAM_TEST_GROUP", "GROUP", "ZONE_CHECK", "CODETEAM_OWNS",
                 "CODETEAM_BUILDQ_TICKET", "CODETEAM_LANDING", "ZONE_CHECK_CMD"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_job_submit_refuses_linter_finding(zt, env, tmp_path, capsys):
    linter = tmp_path / "linter"
    linter.write_text("#!/bin/sh\necho 'warning: this looks wrong'\n"
                      "echo '  --> dirty/x.rs:1:1'\nexit 1\n")
    linter.chmod(0o755)
    env.setenv("ZONE_CHECK_CMD", shlex.quote(str(linter)))
    env.setattr(zt, "top", lambda: tmp_path)
    env.setattr(zt, "record_hit", lambda *args: (None, None, "tree-hash", None, None))
    env.setattr(zt, "git_dir", lambda root: tmp_path)
    env.setattr(zt, "queue_dir", lambda: tmp_path / "q")
    enqueue = Mock(return_value=("t1", False))
    ensure_runner = Mock()
    run_here = Mock()
    env.setattr(zt, "enqueue", enqueue)
    env.setattr(zt, "ensure_runner", ensure_runner)
    env.setattr(zt, "run_here", run_here)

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
