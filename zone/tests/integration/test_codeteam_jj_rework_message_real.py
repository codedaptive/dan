"""Zone integration tests: real jj and Git inside the zone (rule 11).

Contract: v55-rework-message-handback.md, cases 1–8 (lines 51-61)
and the open-folder case (line 87).
"""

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
    "codeteam_jj_rework_message_sandbox",
    Path(__file__).resolve().parents[1] / "validation" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
sandbox = _real.sandbox
jj_folders = _real.jj_folders


@pytest.fixture
def squash_state(sandbox):
    box = sandbox
    box.initialize()
    box.jj("bookmark", "create", "zone/test", "-r", "main")
    zone = box.root / "zone-folder"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone/test", ["zone", "docs"], config=box.config,
    )
    (zone / "zone/src/widget.py").write_text("VALUE = 'first work'\n")
    _real._record(box, zone, "zone/test", "first work")
    made = jj_folders.squash(
        box.repo, zone, "main", "zone/test", "original squash", config=box.config,
    )
    return box, zone, made


def _description(box, zone, revision):
    return box.jj("log", "--no-graph", "-r", revision, "-T", "description", cwd=zone)


def _record_file(box):
    return box.repo / ".jj" / "codeteam-squash-zone%2Ftest"


def _state(box, zone, change_id):
    return (
        box.commit_id("zone/test", cwd=zone),
        box.commit_id("@", cwd=zone),
        box.commit_id(change_id, cwd=zone),
        _description(box, zone, change_id),
        _record_file(box).read_bytes(),
    )


def test_message_only_rewrites_squash_and_preserves_record(squash_state):
    box, zone, original = squash_state
    record = _record_file(box).read_bytes()
    result = jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="new review")
    assert result.change_id == original.change_id
    assert result.commit_id != original.commit_id
    assert box.commit_id(original.change_id, cwd=zone) == result.commit_id
    assert _description(box, zone, original.change_id) == "new review"
    assert box.commit_id("zone/test", cwd=zone) == result.commit_id
    assert box.commit_id("@-", cwd=zone) == result.commit_id
    assert _record_file(box).read_bytes() == record == (original.change_id + "\n").encode()


def test_message_only_moves_bookmark_and_workspace_from_main(squash_state):
    box, zone, original = squash_state
    box.jj("bookmark", "set", "zone/test", "-r", "main", "--allow-backwards", cwd=zone)
    box.jj("new", "main", cwd=zone)
    result = jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="new review")
    assert result.change_id == original.change_id
    assert result.commit_id != original.commit_id
    assert _description(box, zone, original.change_id) == "new review"
    assert box.commit_id("zone/test", cwd=zone) == result.commit_id
    assert box.commit_id("@-", cwd=zone) == result.commit_id


def test_message_with_work_folds_and_relabels_squash(squash_state):
    box, zone, original = squash_state
    (zone / "zone/deps/helper.py").write_text("HELPER = 'folded work'\n")
    _real._record(box, zone, "zone/test", "later work")
    result = jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="revised review")
    assert result.change_id == original.change_id
    assert result.commit_id != original.commit_id
    assert box.commit_id("zone/test", cwd=zone) == result.commit_id
    assert _description(box, zone, original.change_id) == "revised review"
    assert box.git("show", f"{result.commit_id}:zone/deps/helper.py") == "HELPER = 'folded work'"


def test_no_message_and_nothing_to_fold_refuses_without_moving(squash_state):
    box, zone, original = squash_state
    before = _state(box, zone, original.change_id)
    with pytest.raises(jj_folders.JjError, match="nothing to fold"):
        jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config)
    assert _state(box, zone, original.change_id) == before


def test_message_starting_with_dash_is_stored_verbatim(squash_state):
    box, zone, original = squash_state
    jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="-x lead")
    assert _description(box, zone, original.change_id) == "-x lead"


def test_repeating_message_keeps_commit_id(squash_state):
    box, zone, original = squash_state
    jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="same review")
    first = box.commit_id(original.change_id, cwd=zone)
    jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="same review")
    assert box.commit_id(original.change_id, cwd=zone) == first
    assert _description(box, zone, original.change_id) == "same review"


def test_blank_message_refuses_without_repo_operation(squash_state):
    box, zone, original = squash_state
    before = box.jj("op", "log", "-n1", "--no-graph", "-T", "id", cwd=zone)
    with pytest.raises(ValueError):
        jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="   ")
    assert box.jj("op", "log", "-n1", "--no-graph", "-T", "id", cwd=zone) == before


def test_published_squash_refuses_message_without_moving(squash_state):
    box, zone, original = squash_state
    before = _state(box, zone, original.change_id)
    with pytest.raises(jj_folders.JjError, match="no squash out"):
        jj_folders.rework(
            box.repo, zone, original.change_id, "zone/test", config=box.config, message="new review",
        )
    assert _state(box, zone, original.change_id) == before


def test_open_request_folder_refuses_message_without_moving(squash_state):
    box, zone, original = squash_state
    request = box.root / "request-folder"
    jj_folders.add_request_folder(
        box.repo, zone, request, "request-folder", "zone/test", ["zone"], config=box.config,
    )
    assert box.commit_id("@-", cwd=request) == original.commit_id
    before = _state(box, zone, original.change_id)
    request_before = box.commit_id("@", cwd=request)
    with pytest.raises(jj_folders.FoldersOpen) as error:
        jj_folders.rework(box.repo, zone, "main", "zone/test", config=box.config, message="new review")
    assert "request-folder" in error.value.folders
    assert _state(box, zone, original.change_id) == before
    assert box.commit_id("@", cwd=request) == request_before
