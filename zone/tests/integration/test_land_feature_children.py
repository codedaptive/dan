from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.join import cmd_join
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.testing import landing_folders
from dan.testing.landing_folders import exit_code, remote_refs


@pytest.mark.parametrize(
    "dependencies,expected_web",
    [((), False), (("A",), True), (("A", "B"), True)],
    ids=["own-side", "one-producer", "repeated-dependencies"],
)
def test_cmd_wo_cut_feature_children(tmp_path, monkeypatch, dependencies, expected_web):
    c = landing_folders.zone_push_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")
    web = tmp_path / "zwt/web"
    c.ports.history.wuji.zone_folder(c.repo, "web", web)
    (web / "web/producer").write_text("producer\n")
    c.git(web, "add", "web/producer")
    c.git(web, "commit", "-m", "producer side")
    c.ports.features.cut("A", "P", "web", ())
    c.ports.features.cut("B", "P", "web", ("A",))

    args = SimpleNamespace(zone="app", wo="D", goal="consumer", done="consumer builds",
                           parent="P", depends_on=list(dependencies), paths=None)
    assert exit_code(cmd_wo_cut, c.ports, c.team, args) == 0
    tree = Path(c.team.wo("D")["tree"])
    names = c.git(tree, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    assert "app/base" in names
    assert ("web/producer" in names) is expected_web
    child = next(child for child in c.ports.features.feature("P").children if child.id == "D")
    assert child.group == "app"
    assert tuple(child.dependencies) == dependencies
    assert tuple(child.unmet_dependencies) == dependencies
    assert c.tree.exists()


@pytest.mark.parametrize(
    "case,expected_exit,expected_closed,expected_pending",
    [("push", 0, True, False), ("read-back-mismatch", 7, False, False),
     ("cleanup-failed", 6, True, True), ("unrelated-docs", 0, True, False)],
)
def test_cmd_zone_push_feature_children(tmp_path, monkeypatch, capsys, case, expected_exit,
                                        expected_closed, expected_pending):
    c = landing_folders.zone_push_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")
    features = c.ports.features
    features.cut("A", "P", "web", ())
    features.cut("APP", "P", "app", ("A",))
    features.cut("D", "P", "web", ("APP",))
    features.cut("C", "P", "web", ())
    features.close("A")
    assert tuple(next(child for child in features.feature("P").children if child.id == "D").unmet_dependencies) == ("APP",)
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    tip = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    if case == "read-back-mismatch":
        hook = c.remote / "hooks/post-receive"
        hook.write_text('#!/bin/sh\nwhile read old new ref; do git update-ref "$ref" "${new}^"; done\n')
        hook.chmod(0o755)
    if case == "cleanup-failed":
        (c.tree / "app/unsaved").write_text("unsaved\n")
    if case == "unrelated-docs":
        (c.repo / "docs").mkdir()
        (c.repo / "docs/note.md").write_text("unrelated\n")
        c.git(c.repo, "add", "docs/note.md")
        c.git(c.repo, "commit", "-m", "unrelated documentation")

    assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == expected_exit
    children = {child.id: child for child in features.feature("P").children}
    assert (children["APP"].state == "closed") is expected_closed
    assert children["APP"].cleanup_pending is expected_pending
    assert children["C"].state == "open"
    assert not features.feature("P").parent_ready
    assert tuple(children["D"].unmet_dependencies) == (("APP",) if case == "read-back-mismatch" else ())
    if case == "read-back-mismatch":
        assert remote_refs(c)["refs/heads/zone/1.x/app"] != tip
        assert c.tree.exists()
    else:
        assert remote_refs(c)["refs/heads/zone/1.x/app"] == tip
    if case == "cleanup-failed":
        assert c.tree.exists()
        assert exit_code(cmd_folder_remove, c.ports, c.team,
                         SimpleNamespace(wo="APP", force=True, drop=True, reason="discard unsaved")) == 0
        assert not c.tree.exists()
        assert not next(child for child in features.feature("P").children if child.id == "APP").cleanup_pending
    elif case != "read-back-mismatch":
        assert not c.tree.exists()
