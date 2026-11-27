"""Real jj coverage for joining across squashes and rewritten zone commits."""

import importlib.util
import os
from pathlib import Path

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]

_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_join_after_squashes_sandbox",
    Path(__file__).resolve().parents[1] / "validation" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
sandbox = _real.sandbox
jj = _real.jj_folders


@pytest.mark.parametrize("scenario", ["published-then-squashed", "withdrawn", "squash-before-the-list",
                                      "two-published-list-unlinked"])
def test_join_drops_originals_after_squashes(sandbox, monkeypatch, scenario):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config)

    original_changes = []
    for name, text in (
        ("first", "VALUE = 'first joined work'\n"),
        ("second", "VALUE = 'second joined work'\n"),
    ):
        folder = box.root / name
        jj.add_request_folder(box.repo, zone, folder, name, "zone-test", ["zone"], config=box.config)
        (folder / "zone/src/widget.py").write_text(text)
        _real._record(box, folder, f"{name}-tip", f"{name} joined work")
        original_changes.append(box.jj("log", "--no-graph", "-r", f"{name}-tip", "-T", "change_id", cwd=folder))
        joined = jj.join(box.repo, folder, f"{name}-tip", "zone-test", config=box.config)
        assert (joined.status, joined.conflicts) == ("joined", {})
        jj.remove_folder(zone, name, config=box.config)

    request = box.root / "open-request"
    jj.add_request_folder(box.repo, zone, request, "open-request", "zone-test", ["zone"], config=box.config)
    made = jj.squash(box.repo, zone, "main", "zone-test", "first squash", config=box.config)
    assert made.conflicted is False
    if scenario in {"published-then-squashed", "two-published-list-unlinked"}:
        box.jj("bookmark", "set", "main", "-r", made.change_id, cwd=zone)
        later = box.root / "later"
        jj.add_request_folder(box.repo, zone, later, "later", "zone-test", ["zone"], config=box.config)
        (later / "zone/src/widget.py").write_text("VALUE = 'later joined work'\n")
        _real._record(box, later, "later-tip", "later joined work")
        joined = jj.join(box.repo, later, "later-tip", "zone-test", config=box.config)
        assert (joined.status, joined.conflicts) == ("joined", {})
        jj.remove_folder(zone, "later", config=box.config)
        made = jj.squash(box.repo, zone, "main", "zone-test", "second squash", config=box.config)
        assert made.conflicted is False
        assert (box.repo / ".jj" / "codeteam-squash-zone-test").read_text() == made.change_id + "\n"
        if scenario == "two-published-list-unlinked":
            (box.repo / ".jj" / "codeteam-carried-zone-test").unlink()
    elif scenario == "withdrawn":
        jj.withdraw(box.repo, zone, "main", "zone-test", config=box.config)
        assert not (box.repo / ".jj" / "codeteam-squash-zone-test").exists()
    else:
        (box.repo / ".jj" / "codeteam-carried-zone-test").unlink()
        assert (box.repo / ".jj" / "codeteam-squash-zone-test").read_text() == made.change_id + "\n"

    previous_tip = box.commit_id("zone-test", cwd=zone)
    (request / "zone/src/requested.py").write_text("REQUESTED = 'open folder edit'\n")
    _real._record(box, request, "request-tip", "open folder edit")
    moved = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    for change in original_changes:
        assert box.jj(
            "log", "--no-graph", "-r", f"present(change_id({change}))", "-T", "commit_id", cwd=request,
        ) == ""
    if scenario == "squash-before-the-list":
        carried = (box.repo / ".jj" / "codeteam-carried-zone-test").read_text().splitlines()
        assert set(original_changes) <= set(carried)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.jj(
        "log", "--no-graph", "-r", f"{previous_tip}..zone-test",
        "-T", 'description.first_line() ++ "\\n"', cwd=request,
    ).splitlines() == ["open folder edit"]
    assert box.jj("log", "--no-graph", "-r", "::zone-test & conflicts()", "-T", "commit_id", cwd=request) == ""


def test_join_keeps_amend_after_zone_rewrite(sandbox, monkeypatch):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    box = sandbox
    box.initialize()
    zone, request = box.root / "zone-folder", box.root / "open-request"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config)
    jj.add_request_folder(box.repo, zone, request, "open-request", "zone-test", ["zone"], config=box.config)
    (request / "zone/src/widget.py").write_text("VALUE = 'joined work'\n")
    original = _real._record(box, request, "request-tip", "joined work")
    change = box.jj("log", "--no-graph", "-r", "request-tip", "-T", "change_id", cwd=request)
    assert jj.join(box.repo, request, "request-tip", "zone-test", config=box.config).status == "joined"
    box.jj("new", "request-tip", cwd=request)
    box.jj("duplicate", original, cwd=zone)
    box.jj("bookmark", "set", "zone-test", "--allow-backwards", "-r",
           f"children({original}-) ~ ::working_copies()", cwd=zone)
    assert original in box.jj("evolog", "-r", "zone-test", "--no-graph", "-T",
                              'commit.commit_id() ++ "\\n"', cwd=zone).splitlines()
    assert not (box.repo / ".jj/codeteam-carried-zone-test").exists()
    box.jj("edit", "request-tip", cwd=request)
    (request / "zone/src/amended.py").write_text("AMENDED = 'kept'\n")
    assert box.commit_id("request-tip", cwd=request) != original
    assert box.jj("log", "--no-graph", "-r", "request-tip", "-T", "change_id", cwd=request) == change
    moved = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.jj("file", "show", "-r", "zone-test", "zone/src/amended.py", cwd=request) == "AMENDED = 'kept'"
