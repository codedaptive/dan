import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.absent_parent import AbsentParent
from dan.landing.bad_dependency import BadDependency
from dan.landing.checks.command import tool_check
from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.folders.feature_inputs import feature_inputs
from dan.landing.folders.join import cmd_join
from dan.landing.folders.record_feature_results import record_feature_results
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.folders.zit import cmd_zit
from dan.landing.main.cli import parser
from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.testing import landing_folders
from dan.testing.landing_folders import exit_code, remote_refs


def feature_case(tmp_path, monkeypatch):
    return landing_folders.zone_push_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin",
                                          feature=True)


@pytest.mark.parametrize(
    "child,producer,dependencies,expected_code",
    [("B", "missing", ("A",), 3), ("A", "B", ("A",), 3),
     ("B", "A", (), None), ("B", "A", ("A",), None)],
    ids=["unknown-producer", "cycle", "add-twice", "existing-dependency"],
)
def test_feature_add_dependency(tmp_path, monkeypatch, child, producer, dependencies, expected_code):
    c = feature_case(tmp_path, monkeypatch)
    features = c.ports.features
    features.cut("P")
    features.cut("A", parent="P", group="web")
    features.cut("B", parent="P", group="app", depends_on=dependencies)
    if expected_code is not None:
        with pytest.raises(BadDependency) as error:
            features.add_dependency(child, depends_on=producer, at="t1", actor="lead")
        assert error.value.exit_code == expected_code
    else:
        features.add_dependency(child, depends_on=producer, at="t1", actor="lead")
        features.add_dependency(child, depends_on=producer, at="t2", actor="lead")
        children = {item.id: item for item in features.feature("P").children}
        assert tuple(children["B"].dependencies) == ("A",)
        assert tuple(children["B"].unmet_dependencies) == ("A",)


@pytest.mark.parametrize(
    "stored,refusal,expected_code",
    [(None, AbsentParent, 4), ("{", FeatureStoreFault, 5)],
    ids=["missing-parent", "store-fault"],
)
def test_feature_missing_parent(tmp_path, monkeypatch, stored, refusal, expected_code):
    c = feature_case(tmp_path, monkeypatch)
    if stored is not None:
        (c.team.dir / "features.json").write_text(stored)
    with pytest.raises(refusal) as error:
        c.ports.features.feature("missing")
    assert error.value.exit_code == expected_code


@pytest.mark.parametrize(
    "dependencies,expected_web,existing,cycle",
    [((), False, False, False), (("A",), True, False, False),
     (("A", "B"), True, False, False), (("A",), True, True, False),
     (("B",), False, True, True), (("A", "B"), False, True, True)],
    ids=["own-side", "one-producer", "repeated-dependencies", "later-producer", "later-cycle",
         "later-cycle-after-valid-producer"],
)
def test_cmd_wo_cut_feature_children(tmp_path, monkeypatch, capsys, dependencies, expected_web, existing, cycle):
    c = feature_case(tmp_path, monkeypatch)
    web = tmp_path / "zwt/web"
    c.ports.history.wuji.zone_folder(c.repo, "web", web)
    (web / "web/producer").write_text("producer\n")
    c.git(web, "add", "web/producer")
    c.git(web, "commit", "-m", "producer side")
    c.ports.features.cut("P")
    c.ports.features.cut("A", parent="P", group="web")
    if existing:
        c.ports.features.cut("D", parent="P", group="app")
    c.ports.features.cut("B", parent="P", group="web", depends_on=(("D",) if cycle else ("A",)))

    args = parser().parse_args([str(c.team.manifest), "wo-cut", "app", "D", "--goal", "consumer",
                                "--done", "consumer builds", "--parent", "P",
                                *(word for dependency in dependencies for word in ("--depends-on", dependency))])
    before = c.ports.features.feature("P")
    assert exit_code(cmd_wo_cut, c.ports, c.team, args) == (3 if cycle else 0)
    if cycle:
        assert "cycle" in capsys.readouterr().err.lower()
        assert c.ports.features.feature("P") == before
        assert not (c.team.root / "wo/app/D").exists()
        return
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
    "child,dependencies,change",
    [("B", ("A",), "none"), ("C", (), "none"),
     ("B", ("A",), "producer"), ("B", ("A",), "docs")],
    ids=["consumer", "independent", "producer-changed", "unrelated-docs"],
)
def test_cmd_zit_feature_children(tmp_path, monkeypatch, capsys, child, dependencies, change):
    c = feature_case(tmp_path, monkeypatch)
    web = tmp_path / "zwt/web"
    app = tmp_path / "zwt/app"
    c.ports.history.wuji.zone_folder(c.repo, "web", web)
    (web / "web/producer").write_text("producer\n")
    c.git(web, "add", "web/producer")
    c.git(web, "commit", "-m", "producer side")
    (app / "app/tests/integration").mkdir(parents=True)
    (app / "app/tests/integration/test_feature.py").write_text("def test_feature(): pass\n")
    c.git(app, "add", "app/tests/integration/test_feature.py")
    c.git(app, "commit", "-m", "zone test")
    features = c.ports.features
    features.cut("P")
    features.cut("A", parent="P", group="web")
    if child == "B":
        features.close("A")
    else:
        features.cut("B", parent="P", group="web", depends_on=("A",))
    args = parser().parse_args([str(c.team.manifest), "wo-cut", "app", child, "--goal", "work",
                                "--done", "zone passes", "--parent", "P",
                                *(word for dependency in dependencies for word in ("--depends-on", dependency))])
    assert exit_code(cmd_wo_cut, c.ports, c.team, args) == 0
    features.cut("D", parent="P", group="web", depends_on=("B",))
    tree = Path(c.team.wo(child)["tree"])
    (tree / "app/child").write_text("consumer\n")
    c.ports.history.wuji.save(tree, ("app/child",), "child work")
    assert tool_check(c.ports, c.team, tree, child, []) == 0
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo=child)) == 0
    marker = tmp_path / "g4-inputs"
    producer_check = "cat web/producer" if dependencies else "test ! -e web/producer"
    command = f"cat app/child > {shlex.quote(str(marker))} && {producer_check} >> {shlex.quote(str(marker))}"
    c.team.cfg["test"] = f"sh -c {shlex.quote(command)}"
    tip = c.git(c.repo, "rev-parse", "zone/app")

    if change != "none":
        hook = c.remote / "hooks/post-receive"
        hook.write_text('#!/bin/sh\nwhile read old new ref; do git update-ref "$ref" "${new}^"; done\n')
        hook.chmod(0o755)
    assert exit_code(cmd_zit, c.ports, c.team, SimpleNamespace(zone="app", fresh=True)) == (7 if change != "none" else 0)
    assert marker.read_text() == ("consumer\nproducer\n" if dependencies else "consumer\n")
    if change != "none":
        hook.unlink()
        if change == "producer":
            (web / "web/producer").write_text("changed producer\n")
            c.git(web, "add", "web/producer")
            c.git(web, "commit", "-m", "change producer")
        else:
            assert c.git(app, "branch", "--show-current") == "zone/app"
            (app / "docs").mkdir(exist_ok=True)
            (app / "docs/note.md").write_text("unrelated\n")
            c.git(app, "add", "--sparse", "docs/note.md")
            c.git(app, "commit", "-m", "unrelated documentation")
            tip = c.git(app, "rev-parse", "HEAD")
            assert c.git(c.repo, "show", f"{tip}:docs/note.md") == "unrelated"
            marker.write_text("not rerun\n")
            capsys.readouterr()
            assert exit_code(cmd_zit, c.ports, c.team, SimpleNamespace(zone="app", fresh=False)) == 0
            assert "carried from" in capsys.readouterr().out
            assert marker.read_text() == "not rerun\n"
        if change == "producer":
            assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == 3
            assert tree.exists()
            assert exit_code(cmd_zit, c.ports, c.team, SimpleNamespace(zone="app", fresh=True)) == 0
            assert marker.read_text() == "consumer\nchanged producer\n"
    assert remote_refs(c)["refs/heads/zone/1.x/app"] == tip
    assert not tree.exists()
    children = {item.id: item for item in features.feature("P").children}
    assert children[child].state == "closed"
    assert tuple(children["D"].unmet_dependencies) == (() if child == "B" else ("B",))
    assert not features.feature("P").parent_ready


@pytest.mark.parametrize(
    "case,expected_exit,expected_closed,expected_pending",
    [("push", 0, True, False), ("read-back-mismatch", 7, False, False),
     ("cleanup-failed", 6, True, True), ("unrelated-docs", 0, True, False)],
)
def test_cmd_zone_push_feature_children(tmp_path, monkeypatch, capsys, case, expected_exit,
                                        expected_closed, expected_pending):
    c = feature_case(tmp_path, monkeypatch)
    features = c.ports.features
    features.cut("P")
    features.cut("A", parent="P", group="web")
    features.cut("APP", parent="P", group="app", depends_on=("A",))
    features.cut("D", parent="P", group="web", depends_on=("APP",))
    features.cut("C", parent="P", group="web")
    c.team.save_wo({**c.team.wo("APP"), "parent": "P"})
    features.close("A")
    assert tuple(next(child for child in features.feature("P").children if child.id == "D").unmet_dependencies) == ("APP",)
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    c.ports.history.wuji.zone_folder(c.repo, "web", tmp_path / "zwt/web")
    record_feature_results(c.ports, "app", feature_inputs(c.ports, c.team, "app")[1])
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
