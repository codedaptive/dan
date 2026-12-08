"""Real jj coverage for joining from a source already on the zone."""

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
    "codeteam_jj_join_source_on_zone_sandbox",
    Path(__file__).resolve().parents[1] / "integration" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
jj = _real.jj_folders
_tpl_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_join_source_on_zone_template", Path(__file__).with_name("test_codeteam_jj_real_template.py"),
)
_tpl = importlib.util.module_from_spec(_tpl_spec)
_tpl_spec.loader.exec_module(_tpl)


def _build_squashed_with_rework(box):
    """One request joined and its folder removed, the zone squashed, then a rework folder opened: (zone, the rework
    folder, the squash)."""
    box.initialize()
    zone = box.root / "zone-folder"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config)

    first = box.root / "first"
    jj.add_request_folder(box.repo, zone, first, "first", "zone-test", ["zone"], config=box.config)
    (first / "zone/src/first.py").write_text("FIRST = 1\n")
    box.jj("commit", "-m", "first work", cwd=first)
    joined = jj.join(box.repo, first, "@-", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    jj.remove_folder(zone, "first", config=box.config)

    squash = jj.squash(box.repo, zone, "main", "zone-test", "squashed work", config=box.config)
    assert squash.conflicted is False
    rework = box.root / "rework"
    jj.add_request_folder(box.repo, zone, rework, "rework", "zone-test", ["zone"], config=box.config)
    return zone, rework, squash


@pytest.fixture(scope="module")
def rework_template(jj_real_seed):
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("CODETEAM_MANIFEST", raising=False)
        with _tpl._template(patch, jj_real_seed, _build_squashed_with_rework) as restore:
            yield restore


@pytest.fixture
def squashed_with_rework(rework_template, monkeypatch):
    with rework_template() as (box, made):
        # Another module's template may have set its own env since this one was built.
        _real._isolate(monkeypatch, box)
        yield box, *made


@pytest.mark.parametrize("source,cut", [
    pytest.param("zone-tip", "after-rework", id="zone-tip"),
    pytest.param("squash", "after-rework", id="squash"),
    pytest.param("squash", "before-rework", id="below-rework"),
])
def test_join_source_on_zone_keeps_request_commits(squashed_with_rework, source, cut):
    box, zone, rework, squash = squashed_with_rework
    if cut == "after-rework":
        (rework / "zone/src/rework.py").write_text("REWORK = 1\n")
        box.jj("commit", "-m", "rework", cwd=rework)
        joined = jj.join(box.repo, rework, "@-", "zone-test", config=box.config)
        assert (joined.status, joined.conflicts) == ("joined", {})

    request = box.root / "request"
    jj.add_request_folder(box.repo, zone, request, "request", "zone-test", ["zone"], config=box.config)
    (request / "zone/src/request1.py").write_text("REQUEST = 1\n")
    box.jj("commit", "-m", "request one", cwd=request)
    first_commit = box.commit_id("@-", cwd=request)
    first_change = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=request)
    (request / "zone/src/request2.py").write_text("REQUEST = 2\n")
    box.jj("commit", "-m", "request two", cwd=request)
    last_commit = box.commit_id("@-", cwd=request)
    last_change = box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=request)

    if cut == "before-rework":
        (rework / "zone/src/rework.py").write_text("REWORK = 1\n")
        box.jj("commit", "-m", "rework", cwd=rework)
        joined = jj.join(box.repo, rework, "@-", "zone-test", config=box.config)
        assert (joined.status, joined.conflicts) == ("joined", {})
    zone_tip = box.commit_id("zone-test", cwd=rework)
    assert box.commit_id(f"{first_commit}-", cwd=request) == (
        squash.commit_id if cut == "before-rework" else zone_tip
    )

    moved = jj.join(box.repo, request, "@-", "zone-test", config=box.config,
                    source=zone_tip if source == "zone-tip" else squash.commit_id)
    assert (moved.status, moved.conflicts) == ("moved", {})
    new_first = box.commit_id(f"change_id({first_change})", cwd=request)
    new_last = box.commit_id(f"change_id({last_change})", cwd=request)
    if cut == "before-rework":
        assert new_first != first_commit
        assert new_last != last_commit
    else:
        assert new_first == first_commit
        assert new_last == last_commit
    assert box.commit_id(f"{new_first}-", cwd=request) == zone_tip
    assert box.commit_id("@-", cwd=request) == new_last
    assert box.commit_id("zone-test", cwd=request) == zone_tip
    assert (request / "zone/src/request1.py").read_text() == "REQUEST = 1\n"
    assert (request / "zone/src/request2.py").read_text() == "REQUEST = 2\n"

    joined = jj.join(box.repo, request, "@-", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.commit_id("zone-test", cwd=request) == new_last
