import importlib.machinery
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
FOLDER = Path("/virtual/request-42")


@pytest.fixture
def zt(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    loader = importlib.machinery.SourceFileLoader("zone_tool_widen_test", str(ROOT / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    monkeypatch.setattr(module.os, "environ", {"CODETEAM_MANIFEST": "/virtual/team.toml"})
    return module


@pytest.fixture
def calls(zt, monkeypatch):
    events = []
    monkeypatch.setattr(zt, "top", lambda: FOLDER)
    monkeypatch.setattr(zt, "jj_widen_request", lambda root, env: events.append(("widen", root, env)), raising=False)
    monkeypatch.setattr(zt, "snapshot", lambda root: events.append(("snapshot", root)) or "snapshot")
    monkeypatch.setattr(zt, "code_hash", lambda root, scope, snap: events.append(("hash", root)) or "hash")
    return events


def test_check_widens_before_snapshot_and_hash(zt, calls, monkeypatch):
    monkeypatch.setattr(zt, "_guards_load", lambda root: {})
    monkeypatch.setattr(zt, "_guards_save", lambda root, guards: None)
    monkeypatch.setattr(zt, "run_check", lambda *args: (True, [], "test"))
    assert zt.cmd_check(["zone"]) == 0
    assert calls == [("widen", FOLDER, zt.os.environ), ("snapshot", FOLDER), ("hash", FOLDER)]
    assert calls[0][2] is zt.os.environ


@pytest.mark.parametrize("cached", [False, True], ids=["snapshot", "record-hit"])
def test_job_submit_widens_before_snapshot_or_record_hit(zt, calls, monkeypatch, cached):
    monkeypatch.setattr(zt, "queue_dir", lambda: SimpleNamespace(exists=lambda: False))
    monkeypatch.setattr(zt, "guard_run", lambda *args: "refused")

    def record_hit(root, *args):
        calls.append(("record_hit", root))
        return None, None, "hash", None, None

    monkeypatch.setattr(zt, "record_hit", record_hit)
    args = (["--cached"] if cached else []) + ["--", "test-command"]
    assert zt.cmd_job_submit(args) == zt.REFUSED
    expected = [("widen", FOLDER, zt.os.environ)]
    expected += [("record_hit", FOLDER)] if cached else [("snapshot", FOLDER), ("hash", FOLDER)]
    assert calls == expected
    assert calls[0][2] is zt.os.environ


def test_running_job_goes_directly_to_cmd_test_without_widening(zt, calls, monkeypatch):
    zt.os.environ["CODETEAM_BUILDQ_TICKET"] = "ticket"
    forwarded = []
    monkeypatch.setattr(zt, "cmd_test", lambda args: forwarded.append(args) or 17)
    assert zt.cmd_job_submit(["--", "test-command"]) == 17
    assert forwarded == [["--", "test-command"]]
    assert calls == []
