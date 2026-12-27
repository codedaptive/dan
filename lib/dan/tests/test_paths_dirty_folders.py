# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.model.dirty_folder import DirtyFolder
from dan.model.dirty_scan import DirtyScan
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
    assert dirty_folders(files, git, records_dir) == DirtyScan(tuple(expected), unreadable, zones)
