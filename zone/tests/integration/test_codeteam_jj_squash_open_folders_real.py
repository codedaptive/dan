"""Real jj coverage for squashing joined work past an open request folder."""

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
    "codeteam_jj_open_folders_sandbox",
    Path(__file__).resolve().parents[1] / "validation" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
sandbox = _real.sandbox
jj = _real.jj_folders


@pytest.mark.parametrize("scenario", ["no-open-folder", "originals-untouched", "edit-and-join"])
def test_squash_past_open_request_folder(sandbox, monkeypatch, scenario):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config)

    originals = []
    for name, path, text in (
        ("first", "zone/src/widget.py", "VALUE = 'first joined work'\n"),
        ("second", "zone/deps/helper.py", "HELPER = 'second joined work'\n"),
    ):
        folder = box.root / name
        jj.add_request_folder(box.repo, zone, folder, name, "zone-test", ["zone"], config=box.config)
        (folder / path).write_text(text)
        originals.append(_real._record(box, folder, f"{name}-tip", f"{name} joined work"))
        joined = jj.join(box.repo, folder, f"{name}-tip", "zone-test", config=box.config)
        assert (joined.status, joined.conflicts) == ("joined", {})
        jj.remove_folder(zone, name, config=box.config)

    request = box.root / "open-request"
    if scenario == "no-open-folder":
        original_changes = [
            box.jj("log", "--no-graph", "-r", commit, "-T", "change_id", cwd=zone)
            for commit in originals
        ]
    else:
        jj.add_request_folder(box.repo, zone, request, "open-request", "zone-test", ["zone"], config=box.config)
        working = box.commit_id(cwd=request)
        change = box.jj("log", "--no-graph", "-r", "@", "-T", "change_id", cwd=request)
    made = jj.squash(box.repo, zone, "main", "zone-test", "joined work", config=box.config)
    assert made.conflicted is False
    assert box.commit_id("zone-test", cwd=zone) == made.commit_id
    assert box.commit_id("zone-test-", cwd=zone) == box.seed
    assert box.jj("log", "--no-graph", "-r", "zone-test", "-T", "change_id", cwd=zone) == made.change_id
    assert box.git("show", f"{made.commit_id}:zone/src/widget.py") == "VALUE = 'first joined work'"
    assert box.git("show", f"{made.commit_id}:zone/deps/helper.py") == "HELPER = 'second joined work'"

    if scenario == "no-open-folder":
        for change in original_changes:
            assert box.jj("log", "--no-graph", "-r", f"present(change_id({change}))", "-T", "commit_id", cwd=zone) == ""
        return

    if scenario == "originals-untouched":
        for commit in originals:
            assert box.commit_id(f"present({commit})", cwd=request) == commit
        assert box.commit_id(cwd=request) == working
        assert box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T", 'commit_id ++ "\\n"', cwd=request).splitlines() == [working]
        return

    (request / "zone/src/requested.py").write_text("REQUESTED = 'open folder edit'\n")
    _real._record(box, request, "request-tip", "open folder edit")
    moved = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", 'commit_id ++ "\\n"') == ""
    tip = box.commit_id("zone-test", cwd=request)
    assert box.commit_id(f"{made.commit_id} & ::zone-test", cwd=request) == made.commit_id
    assert box.jj(
        "log", "--no-graph", "-r", f"({made.commit_id}..zone-test) ~ empty()",
        "-T", 'description.first_line() ++ "\\n"', cwd=request,
    ).splitlines() == ["open folder edit"]
    assert sorted(box.jj(
        "log", "--no-graph", "-r", f"({made.commit_id}..zone-test) & empty()",
        "-T", 'description.first_line() ++ "\\n"', cwd=request,
    ).splitlines()) == ["first joined work", "second joined work"]
    assert box.git("show", f"{tip}:zone/src/widget.py") == "VALUE = 'first joined work'"
    assert box.git("show", f"{tip}:zone/deps/helper.py") == "HELPER = 'second joined work'"
    assert box.git("show", f"{tip}:zone/src/requested.py") == "REQUESTED = 'open folder edit'"
