"""drop_zone_copy on a divergent squash in a real jj sandbox: the zone's copy is dropped only when main holds the other."""

from contextlib import contextmanager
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
    "codeteam_jj_divergent_drop_helpers",
    Path(__file__).with_name("test_codeteam_jj_rework_divergent_real.py"),
)
_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helpers)
jj = _helpers.jj
_tpl_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_drop_template", Path(__file__).with_name("test_codeteam_jj_real_template.py"),
)
_tpl = importlib.util.module_from_spec(_tpl_spec)
_tpl_spec.loader.exec_module(_tpl)


def diverge(box, zone, made, *, extra, published):
    # The zone's copy: the squash rewritten in the zone folder, so its first commit is hidden and zone/test moves to
    # the copy. extra puts a file in the copy, so its interdiff against the first commit is not empty.
    if extra:
        (zone / "zone/src/extra.py").write_text("EXTRA = 'zone only'\n")
        box.jj("squash", "--into", "zone/test", "-u", cwd=zone)
    box.jj("describe", "zone/test", "-m", "zone copy", cwd=zone)
    # The first commit pushed and fetched back is visible again under the change's ID: into main when published (the
    # incident), else under a bookmark of its own.
    box.git("push", "origin", f"{made.commit_id}:refs/heads/{'main' if published else 'stale-copy'}")
    box.jj("git", "fetch")
    assert len(_helpers.commits(box, zone, made.change_id)) == 2


def _build_squash(box):
    """The state test_codeteam_jj_rework_divergent_real.py's squash_state builds: zone/test's first work squashed onto
    main in the zone folder. (zone, the squash)."""
    box.initialize()
    box.jj("bookmark", "create", "zone/test", "-r", "main")
    zone = box.root / "zone-folder"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone/test", ["zone"], config=box.config)
    (zone / "zone/src/widget.py").write_text("VALUE = 'first work'\n")
    _helpers._real._record(box, zone, "zone/test", "first work")
    return zone, jj.squash(box.repo, zone, "main", "zone/test", "original squash", config=box.config)


def _build_published_copy(box):
    """The squash diverged with no extra file and its first commit published to main: (zone, the squash)."""
    zone, made = _build_squash(box)
    diverge(box, zone, made, extra=False, published=True)
    assert box.commit_id("main", cwd=zone) == made.commit_id
    return zone, made


@contextmanager
def _module_template(seed, build):
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("CODETEAM_MANIFEST", raising=False)
        with _tpl._template(patch, seed, build) as restore:
            yield restore


@contextmanager
def _restored(template, monkeypatch):
    with template() as (box, made):
        # This module's other template set its own env when built; each row takes its own box's.
        _helpers._real._isolate(monkeypatch, box)
        yield box, *made


@pytest.fixture(scope="module")
def squash_template(jj_real_seed):
    with _module_template(jj_real_seed, _build_squash) as restore:
        yield restore


@pytest.fixture(scope="module")
def published_copy_template(jj_real_seed):
    with _module_template(jj_real_seed, _build_published_copy) as restore:
        yield restore


@pytest.fixture
def squash_state(squash_template, monkeypatch):
    with _restored(squash_template, monkeypatch) as state:
        yield state


@pytest.fixture
def published_copy(published_copy_template, monkeypatch):
    with _restored(published_copy_template, monkeypatch) as state:
        yield state


@pytest.mark.parametrize("above", [
    pytest.param(False, id="bookmark-on-copy"),
    pytest.param(True, id="work-above-copy"),
])
def test_drop_zone_copy_keeps_mains_copy(published_copy, above):
    box, zone, made = published_copy
    if above:
        # Zone work recorded on top of the zone copy, with zone/test moved up to it.
        box.jj("new", "zone/test", cwd=zone)
        (zone / "zone/src/above.py").write_text("ABOVE = 'zone work'\n")
        _helpers._real._record(box, zone, "zone/test", "work above the copy")

    dropped = jj.drop_zone_copy(box.repo, "main", zone, "zone/test", made.change_id, config=box.config)

    assert dropped == made.commit_id
    assert _helpers.commits(box, zone, made.change_id) == [made.commit_id]
    assert "zone/test" in box.jj("bookmark", "list", "zone/test", "-T", 'name ++ "\\n"', cwd=zone).splitlines()
    if above:
        assert box.commit_id("zone/test-", cwd=zone) == made.commit_id
        assert box.jj("file", "show", "-r", "zone/test", "zone/src/above.py", cwd=zone) == "ABOVE = 'zone work'"
    else:
        assert box.commit_id("zone/test", cwd=zone) == made.commit_id


@pytest.mark.parametrize("extra,published,open_folder,edit_copy,kind", [
    pytest.param(True, True, False, False, "JjError", id="interdiff-not-empty"),
    pytest.param(False, False, False, False, "Divergent", id="no-copy-published"),
    pytest.param(False, True, True, False, "FoldersOpen", id="folder-open-on-zone-copy"),
    pytest.param(False, True, False, True, "JjError", id="zone-folder-at-is-zone-copy"),
])
def test_drop_zone_copy_refuses_and_changes_nothing(squash_state, extra, published, open_folder, edit_copy, kind):
    box, zone, made = squash_state
    diverge(box, zone, made, extra=extra, published=published)
    if open_folder:
        jj.add_request_folder(box.repo, zone, box.root / "request-folder", "request-folder", "zone/test", ["zone"],
                              config=box.config)
    if edit_copy:
        # The zone folder's own working copy is the zone copy: abandoning it would rewrite the folder's @.
        box.jj("edit", "zone/test", cwd=zone)
    before = _helpers.snapshot(box, zone, made.change_id)

    with pytest.raises(jj.JjError) as caught:
        jj.drop_zone_copy(box.repo, "main", zone, "zone/test", made.change_id, config=box.config)

    error = caught.value
    assert isinstance(error, jj.Divergent) == (kind == "Divergent")
    assert isinstance(error, jj.FoldersOpen) == (kind == "FoldersOpen")
    if kind == "Divergent":
        assert error.safe is None
    if kind == "FoldersOpen":
        assert error.folders == ("request-folder",)
    assert _helpers.snapshot(box, zone, made.change_id) == before
