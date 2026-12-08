"""Real jj coverage for joining across squashes and rewritten zone commits."""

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
    "codeteam_jj_join_after_squashes_sandbox",
    Path(__file__).resolve().parents[1] / "integration" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
jj = _real.jj_folders
_tpl_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_join_after_squashes_template", Path(__file__).with_name("test_codeteam_jj_real_template.py"),
)
_tpl = importlib.util.module_from_spec(_tpl_spec)
_tpl_spec.loader.exec_module(_tpl)


def _build_zone(box):
    """The repo and its zone folder: the zone folder."""
    box.initialize()
    zone = box.root / "zone-folder"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config)
    return zone


def _build_joined_squash(box):
    """Two requests joined on widget.py and their folders removed, an open request folder, then the first squash:
    (zone, request, the joined change IDs, the joined commit IDs, the squash)."""
    zone = _build_zone(box)
    original_changes = []
    original_commits = []
    for name, text in (
        ("first", "VALUE = 'first joined work'\n"),
        ("second", "VALUE = 'second joined work'\n"),
    ):
        folder = box.root / name
        jj.add_request_folder(box.repo, zone, folder, name, "zone-test", ["zone"], config=box.config)
        (folder / "zone/src/widget.py").write_text(text)
        original_commits.append(_real._record(box, folder, f"{name}-tip", f"{name} joined work"))
        original_changes.append(box.jj("log", "--no-graph", "-r", f"{name}-tip", "-T", "change_id", cwd=folder))
        joined = jj.join(box.repo, folder, f"{name}-tip", "zone-test", config=box.config)
        assert (joined.status, joined.conflicts) == ("joined", {})
        jj.remove_folder(zone, name, config=box.config)

    request = box.root / "open-request"
    jj.add_request_folder(box.repo, zone, request, "open-request", "zone-test", ["zone"], config=box.config)
    made = jj.squash(box.repo, zone, "main", "zone-test", "first squash", config=box.config)
    assert made.conflicted is False
    return zone, request, original_changes, original_commits, made


def _build_squashed_originals(box):
    """Two requests joined on files of their own and their folders removed, an open request folder above both, then
    the squash: (zone, request, the joined commit IDs, the second one's change ID)."""
    zone = _build_zone(box)
    originals = []
    for name in ("first", "second"):
        folder = box.root / name
        jj.add_request_folder(box.repo, zone, folder, name, "zone-test", ["zone"], config=box.config)
        (folder / f"zone/src/{name}.py").write_text(f"{name}\n")
        originals.append(_real._record(box, folder, f"{name}-tip", f"{name} work"))
        assert jj.join(box.repo, folder, f"{name}-tip", "zone-test", config=box.config).status == "joined"
        jj.remove_folder(zone, name, config=box.config)

    request = box.root / "open-request"
    jj.add_request_folder(box.repo, zone, request, "open-request", "zone-test", ["zone"], config=box.config)
    for original in originals:
        assert box.jj("log", "--no-graph", "-r", f"present({original}) & ::@", "-T", "commit_id", cwd=request) == original
    change = box.jj("log", "--no-graph", "-r", originals[1], "-T", "change_id", cwd=request)
    assert jj.squash(box.repo, zone, "main", "zone-test", "squash", config=box.config).conflicted is False
    return zone, request, originals, change


@contextmanager
def _module_template(seed, build):
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("CODETEAM_MANIFEST", raising=False)
        with _tpl._template(patch, seed, build) as restore:
            yield restore


@contextmanager
def _restored(template, monkeypatch):
    with template() as (box, made):
        # This module's other templates set their own env when built; each row takes its own box's.
        _real._isolate(monkeypatch, box)
        yield box, made


@pytest.fixture(scope="module")
def zone_template(jj_real_seed):
    with _module_template(jj_real_seed, _build_zone) as restore:
        yield restore


@pytest.fixture(scope="module")
def joined_squash_template(jj_real_seed):
    with _module_template(jj_real_seed, _build_joined_squash) as restore:
        yield restore


@pytest.fixture(scope="module")
def squashed_originals_template(jj_real_seed):
    with _module_template(jj_real_seed, _build_squashed_originals) as restore:
        yield restore


@pytest.fixture
def zone_only(zone_template, monkeypatch):
    with _restored(zone_template, monkeypatch) as state:
        yield state


@pytest.fixture
def joined_squash(joined_squash_template, monkeypatch):
    with _restored(joined_squash_template, monkeypatch) as (box, made):
        yield box, *made


@pytest.fixture
def squashed_originals(squashed_originals_template, monkeypatch):
    with _restored(squashed_originals_template, monkeypatch) as (box, made):
        yield box, *made


@pytest.mark.parametrize("scenario", ["published-then-squashed", "withdrawn", "squash-before-the-list",
                                      "two-published-list-unlinked"])
def test_join_drops_originals_after_squashes(joined_squash, scenario):
    box, zone, request, original_changes, original_commits, made = joined_squash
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
        assert set(original_commits) <= {fields[1] for line in carried if len(fields := line.split()) == 2}
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.jj(
        "log", "--no-graph", "-r", f"{previous_tip}..zone-test",
        "-T", 'description.first_line() ++ "\\n"', cwd=request,
    ).splitlines() == ["open folder edit"]
    assert box.jj("log", "--no-graph", "-r", "::zone-test & conflicts()", "-T", "commit_id", cwd=request) == ""


def test_join_drops_pre_rebase_zone_copies(zone_only):
    box, zone = zone_only
    first, second = (box.root / name for name in ("first", "second"))
    jj.add_request_folder(box.repo, zone, first, "first", "zone-test", ["zone"], config=box.config)
    (first / "zone/src/first.py").write_text("first\n")
    first_original = _real._record(box, first, "first-commit", "first original")
    box.jj("new", cwd=first)
    (first / "zone/src/second.py").write_text("second\n")
    second_original = _real._record(box, first, "first-tip", "second original")
    changes = box.jj("log", "--no-graph", "-r", "main..first-tip", "-T", 'change_id ++ "\\n"', cwd=first).splitlines()
    jj.add_request_folder(box.repo, zone, second, "second", "zone-test", ["zone"], config=box.config)
    advance = box.root / "advance"
    jj.add_request_folder(box.repo, zone, advance, "advance", "zone-test", ["zone"], config=box.config)
    (advance / "zone/src/zone.py").write_text("zone\n")
    _real._record(box, advance, "advance-tip", "zone advance")
    assert jj.join(box.repo, advance, "advance-tip", "zone-test", config=box.config).status == "joined"
    jj.remove_folder(zone, "advance", config=box.config)
    moved = jj.join(box.repo, first, "first-tip", "zone-test", config=box.config)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, first, "first-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    evolution = box.jj("evolog", "-r", "::zone-test", "--no-graph", "-T", 'commit.commit_id() ++ "\\n"', cwd=first)
    assert first_original in evolution.splitlines(), evolution
    jj.remove_folder(zone, "first", config=box.config)
    previous_tip = box.commit_id("zone-test", cwd=zone)
    box.jj("new", second_original, cwd=second)
    for original in (first_original, second_original):
        visible = box.jj("log", "--no-graph", "-r", f"present({original}) & ::@", "-T", "commit_id", cwd=second)
        assert visible == original, visible
    (second / "zone/src/own.py").write_text("own\n")
    _real._record(box, second, "second-tip", "second folder work")
    moved = jj.join(box.repo, second, "second-tip", "zone-test", config=box.config)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, second, "second-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    descriptions = box.jj("log", "--no-graph", "-r", f"{previous_tip}..zone-test", "-T",
                          'description.first_line() ++ "\\n"', cwd=second)
    assert descriptions.splitlines() == ["second folder work"], descriptions
    divergent = box.jj("log", "--no-graph", "-r", "::zone-test & divergent()", "-T", "commit_id", cwd=second)
    assert divergent == "", divergent
    for original in (first_original, second_original):
        visible = box.jj("log", "--no-graph", "-r", f"present({original})", "-T", 'if(hidden, "", commit_id)', cwd=second)
        assert visible == "", visible
    for change in changes:
        visible = box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T", 'commit_id ++ "\\n"', cwd=second)
        assert len(visible.splitlines()) == 1, visible


@pytest.mark.parametrize("scenario", ["list", "legacy-list", "describe"])
def test_join_keeps_amend_of_squash_original(squashed_originals, scenario):
    box, zone, request, originals, change = squashed_originals
    carried = box.repo / ".jj" / "codeteam-carried-zone-test"
    if scenario == "legacy-list":
        carried.write_text("".join(line.split()[0] + "\n" for line in carried.read_text().splitlines()))

    box.jj("edit", originals[1], cwd=request)
    if scenario == "describe":
        box.jj("describe", originals[1], "-m", "second work, described", cwd=request)
    else:
        (request / "zone/src/amended.py").write_text("AMENDED = 'kept'\n")
    box.jj("new", cwd=request)
    assert box.commit_id("@-", cwd=request) != originals[1]
    assert box.jj("log", "--no-graph", "-r", "@-", "-T", "change_id", cwd=request) == change
    (request / "zone/src/requested.py").write_text("REQUESTED = 'own'\n")
    _real._record(box, request, "request-tip", "request work")
    moved = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (moved.status, moved.conflicts) == ("moved", {})
    joined = jj.join(box.repo, request, "request-tip", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    if scenario == "describe":
        descriptions = box.jj("log", "--no-graph", "-r", "::zone-test", "-T",
                              'description.first_line() ++ "\\n"', cwd=request).splitlines()
        assert "second work, described" in descriptions
    else:
        assert box.jj("file", "show", "-r", "zone-test", "zone/src/amended.py", cwd=request) == "AMENDED = 'kept'"
    assert box.jj("log", "--no-graph", "-r", f"present({originals[0]})", "-T", 'if(hidden, "", commit_id)', cwd=request) == ""
    assert box.jj("log", "--no-graph", "-r", "::zone-test & conflicts()", "-T", "commit_id", cwd=request) == ""


def test_join_keeps_amend_after_zone_rewrite(zone_only):
    box, zone = zone_only
    request = box.root / "open-request"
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


def test_join_already_on_zone_stays_joined(zone_only):
    box, zone = zone_only
    first, later = (box.root / name for name in ("first", "later"))
    jj.add_request_folder(box.repo, zone, first, "first", "zone-test", ["zone"], config=box.config)
    (first / "zone/src/first.py").write_text("first\n")
    first_commit = _real._record(box, first, "first-tip", "first work")
    box.jj("new", cwd=first)
    joined = jj.join(box.repo, first, "@-", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.commit_id("zone-test", cwd=zone) == first_commit

    jj.add_request_folder(box.repo, zone, later, "later", "zone-test", ["zone"], config=box.config)
    assert box.commit_id("@-", cwd=later) == first_commit
    (later / "zone/src/later.py").write_text("later\n")
    later_commit = _real._record(box, later, "later-tip", "later work")
    box.jj("new", cwd=later)
    joined = jj.join(box.repo, later, "@-", "zone-test", config=box.config)
    assert (joined.status, joined.conflicts) == ("joined", {})
    assert box.commit_id("zone-test", cwd=zone) == later_commit
    jj.remove_folder(zone, "later", config=box.config)
    assert box.commit_id("@-", cwd=first) == first_commit

    joined = jj.join(box.repo, first, "@-", "zone-test", config=box.config)
    assert joined.status == "joined"
    assert joined.conflicts == {}
    assert box.commit_id("zone-test", cwd=zone) == later_commit
    assert box.commit_id("@-", cwd=first) == first_commit
