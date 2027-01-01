# codechi:test zut
import json
from os.path import normpath
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.publication_reader import FakePublicationReader
from dan.model.dirty_folder import DirtyFolder
from dan.paths.dirty_folders import CLEAN_COMMAND, dirty_folders


@pytest.mark.parametrize("records,folders,ledger,expected,tracked,raw_records,unreadable,zones", [
    *[pytest.param(*row.values, (), {}, (), (), id=row.id) for row in (
    pytest.param({"x.retired.json": {}}, [], "", [], id="retired-gone"),
    pytest.param({"x.retired.json": {}}, ["/t/wo/x"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-retired", "make zone-clean")], id="retired-on-disk"),
    pytest.param({"x.landed.json": {}}, ["/t/wo/x"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")], id="landed"),
    pytest.param({"x.json": {"joined": True}}, ["/t/wo/x"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-joined", "make zone-clean")], id="joined"),
    pytest.param({"x.json": {"retired": True, "joined": True}}, ["/t/wo/x"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-retired", "make zone-clean")], id="live-retired"),
    pytest.param({"x.json": {}}, ["/t/wo/x"], "", [], id="open"),
    pytest.param({"x.landed.json": {}}, ["/t/wo/x/target"], "", [
        DirtyFolder("/t/wo/x", "build-output:target", "make zone-clean"),
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")], id="tree-target"),
    pytest.param({"x.landed.json": {"paths": ["pkg"]}}, ["/t/wo/x/pkg/target"], "", [
        DirtyFolder("/t/wo/x", "build-output:target", "make zone-clean"),
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")], id="package-target"),
    pytest.param({"x.landed.json": {"paths": ["pkg"]}}, ["/t/wo/x/target", "/t/wo/x/pkg/target"], "", [
        DirtyFolder("/t/wo/x", "build-output:target", "make zone-clean"),
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")], id="duplicate-target"),
    pytest.param({"x.landed.json": {}}, ["/t/wo/x/a/b/__pycache__"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")], id="deep-not-scanned"),
    pytest.param({"x.landed.json": {}}, ["/t/wo/x/target"], "kept: /t/wo/x 2026-12-23 waits for review\n", [], id="kept"),
    pytest.param({"heron.retired.json": {}}, ["/t/wo/x/target"], "kept: /t/wo/x 2031-05-06 otter asks\n", [],
        id="kept-retired"),
    pytest.param({}, [], "", [], id="empty"),
    pytest.param({"x.txt": {}, "nested/x.landed.json": {}}, ["/t/wo/x"], "", [], id="direct-json-only"),
    )],
    pytest.param({"x.landed.json": {}}, ["/t/wo/x/target"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")],
        ("target/tracked.txt",), {}, (), (), id="tracked-tree-target"),
    pytest.param({}, ["/t/wo/shared/y"], "", [
        DirtyFolder("/t/wo/shared/y", "unreadable-record", "make zone-clean")],
        (), {"y.json": "{"}, ("y.json",), (("y.json", "shared"),), id="bad-json-existing"),
    pytest.param({}, ["/t/wo/shared/y"], "", [
        DirtyFolder("/t/wo/shared/y", "unreadable-record", "make zone-clean")],
        (), {"y.landed.json": '{}'}, ("y.landed.json",), (("y.landed.json", "shared"),), id="missing-tree-existing"),
    pytest.param({}, [], "", [], (), {"y.landed.json": '{}'}, ("y.landed.json",),
        (("y.landed.json", None),), id="missing-tree-gone"),
    pytest.param({}, ["/t/wo/shared/agent-y"], "", [
        DirtyFolder("/t/wo/shared/agent-y", "unreadable-record", "make zone-clean")],
        (), {"agent-y.landed.json": "{"}, ("agent-y.landed.json",),
        (("agent-y.landed.json", "shared"),), id="bad-json-agent"),
    pytest.param({}, ["/t/wo/shared/y"], "", [], (), {
        "y.json": "{", "other.json": '{"tree": "/t/wo/shared/y", "zone": "shared"}'},
        ("y.json",), (("y.json", "shared"),), id="bad-json-readable-record"),
    pytest.param({}, [], "", [], (), {"y.json": "{"}, ("y.json",), (("y.json", None),), id="bad-json-gone"),
    pytest.param({}, ["/t/land/wo/y.json"], "", [], (), {}, ("y.json",), (("y.json", None),), id="record-folder"),
    pytest.param({}, ["/t/wo/loop/y"], "", [
        DirtyFolder("/t/wo/loop/y", "unreadable-record", "make zone-clean")],
        (), {"y.retired.json": "{"}, ("y.retired.json",), (("y.retired.json", "loop"),), id="other-zone"),
    pytest.param({}, ["/t/wo/shared/y"], "", [
        DirtyFolder("/t/wo/shared/y", "unreadable-record", "make zone-clean")],
        (), {"y.json": "{", "y.landed.json": "{"}, ("y.json", "y.landed.json"),
        (("y.json", "shared"), ("y.landed.json", "shared")), id="same-stem"),
    pytest.param({}, ["/t/wo/shared/y", "/t/wo/loop/y"], "", [
        DirtyFolder("/t/wo/loop/y", "unreadable-record", "make zone-clean"),
        DirtyFolder("/t/wo/shared/y", "unreadable-record", "make zone-clean")],
        (), {"y.json": "{"}, ("y.json",), (("y.json", None),), id="multiple-zones"),
    pytest.param({"heron.retired.json": {"held": {"because": "otter review", "at": "2031-05-07T10:00:00+00:00"}}},
        ["/t/wo/x/target", "/t/wo/shared/otter"], "", [
        DirtyFolder("/t/wo/shared/otter", "unreadable-record", "make zone-clean")],
        (), {"otter.json": "{"}, ("otter.json",), (("otter.json", "shared"),), id="held-beside-unreadable"),
    pytest.param({"x.landed.json": {"paths": ["../y"]}}, ["/t/wo/x", "/t/wo/y/target"], "", [
        DirtyFolder("/t/wo/x", "on-disk-after-landed", "make zone-clean")],
        (), {}, (), (), id="path-escape"),
    pytest.param({}, [], "", [], (), {"c.json": "{", "a.landed.json": "{}", "e.json": "[]", "d.retired.json": "{", "b.json": "1",
        "f.json": "{"}, ("a.landed.json", "b.json", "c.json", "d.retired.json", "e.json", "f.json"),
        (("a.landed.json", None), ("b.json", None), ("c.json", None), ("d.retired.json", None),
         ("e.json", None), ("f.json", None)), id="unreadable-sorted"),
])
def test_dirty_folders(records, folders, ledger, expected, tracked, raw_records, unreadable, zones):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    git = FakeGit(clock)
    git.init("/t/wo/x")
    for path in tracked:
        git.working("/t/wo/x").files[path] = b"tracked"
    git.stage("/t/wo/x", tracked)
    records_dir = Path("/t/land/wo")
    files.ensure_folder(records_dir)
    for name, fields in records.items():
        path = records_dir / name
        files.ensure_folder(path.parent)
        files.write_text(path, json.dumps({"tree": "/t/wo/x", "zone": "shared", **fields}))
    for name, text in raw_records.items():
        files.write_text(records_dir / name, text)
    for folder in folders:
        files.ensure_folder(folder)
    if ledger:
        files.ensure_folder("/t/workcrews/shared")
        files.write_text("/t/workcrews/shared/.ledger.md", ledger)
    assert CLEAN_COMMAND == "make zone-clean"
    scan = dirty_folders(files, git, records_dir)
    assert tuple((row.folder, row.why, row.command) for row in scan.rows) == tuple(
        (row.folder, row.why, row.command) for row in expected
    )
    assert scan.unreadable == unreadable
    assert scan.unreadable_zones == zones
    for row in scan.rows:
        if row.why == "unreadable-record":
            assert (row.zone, row.request) == (Path(row.folder).parent.name, Path(row.folder).name)


@pytest.mark.parametrize("name,fields,observation,expected_rows,expected_unjoined", [
    pytest.param("alpha.json", {}, None, (), True, id="open-build"),
    pytest.param("alpha.json", {}, ("published", None, None), (), True, id="open-conflicting-publication"),
    pytest.param("alpha.json", "{", ("failed", "push", "refused"), (
        DirtyFolder("/t/wo/shared/alpha", "unreadable-record", "make zone-clean", "shared", "alpha", "unjoined"),
    ), (), id="unreadable-conflicting-publication"),
    pytest.param("alpha.retired.json", {}, None, (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "retired-before-join"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-retired", "make zone-clean", "shared", "alpha", "retired-before-join"),
    ), (), id="retired-without-join"),
    pytest.param("alpha.json", {"retired": True}, None, (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "retired-before-join"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-retired", "make zone-clean", "shared", "alpha", "retired-before-join"),
    ), (), id="inline-retired-without-join"),
    pytest.param("alpha.retired.json", {}, ("published", None, None), (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "retired-before-join"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-retired", "make zone-clean", "shared", "alpha", "retired-before-join"),
    ), (), id="retired-without-join-conflicting-publication"),
    pytest.param("alpha.json", {"joined": True, "retired": True}, ("failed", "zone-test", "test failed"), (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "failed", "zone-test", "test failed"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-retired", "make zone-clean", "shared", "alpha", "failed", "zone-test", "test failed"),
    ), (), id="joined-then-retired"),
    pytest.param("alpha.json", {"joined": True}, None, (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "joined"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-joined", "make zone-clean", "shared", "alpha", "joined"),
    ), (), id="joined-no-evidence"),
    pytest.param("alpha.landed.json", {}, None, (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "joined"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-landed", "make zone-clean", "shared", "alpha", "joined"),
    ), (), id="landed-no-evidence"),
    pytest.param("alpha.json", {"joined": True}, ("push-pending", None, None), (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "push-pending"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-joined", "make zone-clean", "shared", "alpha", "push-pending"),
    ), (), id="push-pending"),
    pytest.param("alpha.landed.json", {}, ("published", None, None), (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "published"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-landed", "make zone-clean", "shared", "alpha", "published"),
    ), (), id="verified-publication"),
    pytest.param("alpha.json", {"joined": True}, ("failed", "zone-test", "test failed"), (
        DirtyFolder("/t/wo/shared/alpha", "build-output:target", "make zone-clean", "shared", "alpha", "failed", "zone-test", "test failed"),
        DirtyFolder("/t/wo/shared/alpha", "on-disk-after-joined", "make zone-clean", "shared", "alpha", "failed", "zone-test", "test failed"),
    ), (), id="failed-landing"),
])
def test_dirty_folders_with_publication(name, fields, observation, expected_rows, expected_unjoined):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    git = FakeGit(clock)
    tree = "/t/wo/shared/alpha"
    git.init(tree)
    files.ensure_folder(Path(tree) / "target")
    records_dir = Path("/t/land/wo")
    files.ensure_folder(records_dir)
    files.write_text(records_dir / name, fields if isinstance(fields, str) else json.dumps(
        {"tree": tree, "zone": "shared", **fields}))
    publication = FakePublicationReader({
        ("shared", "alpha"): observation,
        ("loop", "alpha"): ("published", None, None),
        ("shared", "other"): ("failed", "push", "refused"),
    })
    publication.observe = Mock(wraps=publication.observe)

    scan = dirty_folders(files, git, records_dir, publication=publication)

    if name.endswith(".landed.json") or isinstance(fields, dict) and "joined" in fields:
        publication.observe.assert_called_once_with("shared", "alpha")
    else:
        publication.observe.assert_not_called()
    assert scan.rows == expected_rows
    if expected_unjoined:
        assert isinstance(scan.unjoined, tuple)
        assert len(scan.unjoined) == 2
        assert {row.why for row in scan.unjoined} == {"build-output:target", "on-disk-unjoined"}
        assert {(row.folder, row.command, row.zone, row.request, row.state, row.step, row.reason)
                for row in scan.unjoined} == {
            ("/t/wo/shared/alpha", "make zone-clean", "shared", "alpha", "unjoined", None, None)
        }
    else:
        assert scan.unjoined == ()
    assert scan.unreadable == (("alpha.json",) if isinstance(fields, str) else ())
    assert scan.unreadable_zones == ((("alpha.json", "shared"),) if isinstance(fields, str) else ())


HERON = {"wo": "heron", "zone": "shared", "tree": "/t/wo/shared/heron", "workspace": "rwt-heron",
         "cut": "2031-05-06T07:08:09+00:00"}
HELD = {"because": "otter review", "at": "2031-05-07T10:00:00+00:00"}
KEPT_REASON = "folder kept: 2 paths no request tip holds"
LATER = "2031-05-08T07:08:09+00:00"
RETIRED = (("build-output:target", "retired-before-join"), ("on-disk-after-retired", "retired-before-join"))
LIVE = (("build-output:target", "unjoined"), ("on-disk-unjoined", "unjoined"))
JOINED = (("build-output:target", "joined"), ("on-disk-after-joined", "joined"))
BRANCH_ONLY = {"workspace": None, "branch": "wo/shared/heron"}


@pytest.mark.parametrize("retired,live,rows,unjoined", [
    pytest.param({}, None, RETIRED, (), id="standalone"),
    pytest.param({"retired_reason": KEPT_REASON, "removed_by": "folder-remove"}, None, RETIRED, (),
        id="reason-with-remover"),
    pytest.param({"held": HELD}, None, (), (), id="held"),
    pytest.param({"held": HELD}, {}, (), LIVE, id="held-beside-live"),
    pytest.param(None, {"retired": LATER, "held": HELD}, (), (), id="held-inline-retired"),
    pytest.param({"retired_reason": KEPT_REASON}, None, (), (), id="reason-without-remover"),
    pytest.param({"retired_reason": "abandoned, remove this folder"}, None, (), (), id="reason-prose-not-parsed"),
    pytest.param({}, {}, RETIRED, LIVE, id="same-cut"),
    pytest.param({}, {"cut": "2031-05-06T09:08:09+02:00"}, RETIRED, LIVE, id="same-instant-other-offset"),
    pytest.param({}, {"tree": "/t/wo/shared/./heron"}, RETIRED, LIVE, id="same-normalized-tree"),
    pytest.param({}, {"tree": "/t/wo/shared/./heron", "cut": LATER}, (), LIVE,
        id="superseded-by-later-cut-normalized-tree"),
    pytest.param(BRANCH_ONLY, BRANCH_ONLY, RETIRED, LIVE, id="same-branch"),
    pytest.param({}, {"cut": LATER}, (), LIVE, id="superseded-by-later-cut"),
    pytest.param({}, {"cut": LATER, "joined": LATER}, JOINED, (), id="superseded-by-joined-later-cut"),
    pytest.param({}, {"cut": "2031-05-06T07:08:09+01:00"}, (), LIVE, id="same-clock-other-instant"),
    pytest.param({"cut": "2031-05-06T07:08:09"}, {"cut": "2031-05-06T07:08:09"}, (), LIVE, id="naive-cuts"),
    pytest.param({"cut": "heron-dawn"}, {"cut": "heron-dawn"}, (), LIVE, id="invalid-cuts"),
    pytest.param({"cut": None}, {"cut": None}, (), LIVE, id="absent-cuts"),
    pytest.param({}, {"wo": "otter"}, (), LIVE, id="other-wo"),
    pytest.param({}, {"zone": "loop"}, (), LIVE, id="other-zone"),
    pytest.param({}, {"workspace": "rwt-otter"}, (), LIVE, id="other-workspace"),
    pytest.param(BRANCH_ONLY, {**BRANCH_ONLY, "branch": "wo/shared/otter"}, (), LIVE, id="other-branch"),
])
def test_dirty_folders_retirement_duty(retired, live, rows, unjoined):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    git = FakeGit(clock)
    git.init(HERON["tree"])
    files.ensure_folder(Path(HERON["tree"]) / "target")
    records_dir = Path("/t/land/wo")
    files.ensure_folder(records_dir)
    for name, fields in (("heron.retired.json", retired), ("heron.json", live)):
        if fields is not None:
            record = {key: value for key, value in {**HERON, **fields}.items() if value is not None}
            files.write_text(records_dir / name, json.dumps(record))

    scan = dirty_folders(files, git, records_dir)

    assert tuple((row.why, row.state) for row in scan.rows) == rows
    assert tuple((row.why, row.state) for row in scan.unjoined) == unjoined
    assert {(normpath(row.folder), row.request, row.command) for row in (*scan.rows, *scan.unjoined)} <= {
        (HERON["tree"], "heron", "make zone-clean")}
    assert scan.unreadable == ()
