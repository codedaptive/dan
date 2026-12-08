"""Real jj coverage for joining a request after its zone was squashed."""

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
    "codeteam_jj_join_after_squash_sandbox",
    Path(__file__).resolve().parents[1] / "integration" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
jj = _real.jj_folders
_tpl_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_join_after_squash_template", Path(__file__).with_name("test_codeteam_jj_real_template.py"),
)
_tpl = importlib.util.module_from_spec(_tpl_spec)
_tpl_spec.loader.exec_module(_tpl)


def _build_squashed(box):
    """Two requests joined and their folders removed, an open request folder, then the zone squashed: (the open request
    folder, the two joined change IDs, the squash)."""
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
    made = jj.squash(box.repo, zone, "main", "zone-test", "joined work", config=box.config)
    assert made.conflicted is False
    return request, original_changes, made


@pytest.fixture(scope="module")
def squashed_template(jj_real_seed):
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("CODETEAM_MANIFEST", raising=False)
        with _tpl._template(patch, jj_real_seed, _build_squashed) as restore:
            yield restore


@pytest.fixture
def squashed(squashed_template, monkeypatch):
    with squashed_template() as (box, made):
        # Another module's template may have set its own env since this one was built.
        _real._isolate(monkeypatch, box)
        yield box, *made


@pytest.mark.parametrize("scenario", ["before-any-rebase", "after-conflicted-join", "no-own-commit"])
def test_integration_join_after_squash_drops_joined_ancestors(squashed, scenario):
    box, request, original_changes, made = squashed
    if scenario != "no-own-commit":
        (request / "zone/src/requested.py").write_text("REQUESTED = 'open folder edit'\n")
        _real._record(box, request, "request-tip", "open folder edit")
    revision = "@-" if scenario == "no-own-commit" else "request-tip"

    if scenario == "after-conflicted-join":
        box.jj("rebase", "-b", "request-tip", "-o", "zone-test", cwd=request)
        assert box.jj(
            "log", "--no-graph", "-r", "(zone-test..request-tip) & conflicts()",
            "-T", 'commit_id ++ "\\n"', cwd=request,
        )

    moved = jj.join(box.repo, request, revision, "zone-test", config=box.config)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, request, revision, "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.jj(
        "log", "--no-graph", "-r", f"{made.commit_id}..zone-test",
        "-T", 'description.first_line() ++ "\\n"', cwd=request,
    ).splitlines() == ([] if scenario == "no-own-commit" else ["open folder edit"])
    for change in original_changes:
        assert box.jj(
            "log", "--no-graph", "-r", f"present(change_id({change}))", "-T", "commit_id", cwd=request,
        ) == ""
    assert box.jj("log", "--no-graph", "-r", "::zone-test & conflicts()", "-T", "commit_id", cwd=request) == ""
    assert box.jj("log", "--no-graph", "-r", "divergent()", "-T", "commit_id", cwd=request) == ""
    tip = box.commit_id("zone-test", cwd=request)
    assert box.git("show", f"{tip}:zone/src/widget.py") == "VALUE = 'second joined work'"
    if scenario != "no-own-commit":
        assert box.git("show", f"{tip}:zone/src/requested.py") == "REQUESTED = 'open folder edit'"
