from pathlib import Path
from types import SimpleNamespace

import pytest

from zone_tool.cmd_job_submit import REFUSED


FOLDER = Path("/virtual/request-42")


@pytest.fixture
def zt(zt, monkeypatch):
    monkeypatch.setattr(zt.os, "environ", {"CODETEAM_MANIFEST": "/virtual/team.toml"})
    return zt


@pytest.fixture
def calls(zt, patch_zt):
    events = []
    patch_zt("top", lambda: FOLDER)
    patch_zt("jj_widen_request", lambda root, env: events.append(("widen", root, env)))
    patch_zt("snapshot", lambda root: events.append(("snapshot", root)) or "snapshot")
    patch_zt("code_hash", lambda root, scope, snap: events.append(("hash", root)) or "hash")
    return events


def test_check_widens_before_snapshot_and_hash(zt, calls, patch_zt):
    patch_zt("_guards_load_strict", lambda root: {})
    patch_zt("guards_write_back", lambda root, guards: None)
    patch_zt("run_check", lambda *args: (True, [], "test"))
    assert zt.cmd_check(["zone"]) == 0
    assert calls == [("widen", FOLDER, zt.os.environ), ("snapshot", FOLDER), ("hash", FOLDER)]
    assert calls[0][2] is zt.os.environ


@pytest.mark.parametrize("cached", [False, True], ids=["snapshot", "record-hit"])
def test_job_submit_widens_before_snapshot_or_record_hit(zt, calls, patch_zt, cached):
    patch_zt("queue_dir", lambda: SimpleNamespace(exists=lambda: False))
    patch_zt("guard_run", lambda *args: "refused")

    def record_hit(root, *args):
        calls.append(("record_hit", root))
        return None, None, "hash", None, None

    patch_zt("record_hit", record_hit)
    args = (["--cached"] if cached else []) + ["--", "test-command"]
    assert zt.cmd_job_submit(args) == REFUSED
    expected = [("widen", FOLDER, zt.os.environ)]
    expected += [("record_hit", FOLDER)] if cached else [("snapshot", FOLDER), ("hash", FOLDER)]
    assert calls == expected
    assert calls[0][2] is zt.os.environ


def test_running_job_goes_directly_to_cmd_test_without_widening(zt, calls, patch_zt):
    zt.os.environ["CODETEAM_BUILDQ_TICKET"] = "ticket"
    forwarded = []
    patch_zt("cmd_test", lambda args: forwarded.append(args) or 17)
    assert zt.cmd_job_submit(["--", "test-command"]) == 17
    assert forwarded == [["--", "test-command"]]
    assert calls == []
