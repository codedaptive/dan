"""Ending or shrinking a set releases committed work without its partner ancestry. Not when the work conflicts off
the partner merge (conflict), or its @ edits on top do (edits-on-top), or it was already conflicted
(already-conflicted): then the record stays stamped, stdout names it, and no commit is left moved off its parents."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark


@pytest.mark.parametrize("case", ["first", "fix", "shrink", "empty-merge", "conflict",
                                  "edits-on-top", "already-conflicted"])
def test_set_releases_committed_ancestry(sandbox, case):
    box = sandbox
    if case == "shrink":
        box.manifest.write_text(box.manifest.read_text().replace(
            '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
        ))
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    app, lib = box.commit_id("zone/app"), box.commit_id("zone/lib")
    if case == "already-conflicted":
        other = box.cut("other-app")
    members = ["lib:wl", "app:wa"]
    if case == "shrink":
        members.append("other:wo")
    box.land("set", "S", *members)
    tree = box.cut("wa")
    if case == "empty-merge":
        box.jj("commit", "-m", "empty partner merge", cwd=tree)
    if case == "conflict":
        (tree / "lib/l.txt").write_text("committed edit\n")
    else:
        (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    if case == "edits-on-top":
        (tree / "lib/l.txt").write_text("uncommitted edit\n")
    if case == "already-conflicted":
        (other / "app/a.txt").write_text("another application change\n")
        box.jj("commit", "-m", "competing work", cwd=other)
        box.jj("bookmark", "move", "zone/app", "--to", "@-", cwd=other)
        box.land("join", "wa", expected=2)
        request = 'description(substring:"application change") & ::@'
        assert box.jj("log", "--no-graph", "-r", request, "-T", "conflict", cwd=tree).stdout == "true"
        before_parents = box.jj("log", "--no-graph", "-r", request, "-T",
                                'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
    if case == "fix":
        box.land("join", "wa", expected=3)
        (tree / "app/b.txt").write_text("application fix\n")
        box.jj("commit", "-m", "application fix", cwd=tree)
    if case == "shrink":
        box.land("set", "S", "lib:wl", "other:wo")
    else:
        result = box.land("set", "S", "--end")

    if case in ("edits-on-top", "already-conflicted"):
        assert box.record("wa")["v55_set"] == "S"
        lines = [line for line in result.stdout.splitlines() if line.startswith("set S: wa stays stamped")]
        assert len(lines) == 1 and str(tree) in lines[0]
        request = 'description(substring:"application change") & ::@'
        parents = box.jj("log", "--no-graph", "-r", request, "-T",
                         'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
        if case == "already-conflicted":
            assert parents == before_parents
        else:
            assert parents == [app, lib]
            assert box.jj("log", "--no-graph", "-r", request, "-T", "conflict", cwd=tree).stdout == "false"
            assert box.jj("log", "--no-graph", "-r", "@", "-T", "conflict", cwd=tree).stdout == "false"
            assert (tree / "lib/l.txt").read_text() == "uncommitted edit\n"
        return

    if case == "conflict":
        assert box.record("wa")["v55_set"] == "S"
        lines = [line for line in result.stdout.splitlines() if line.startswith("set S: wa stays stamped")]
        assert len(lines) == 1 and str(tree) in lines[0]
        request = 'description(substring:"application change") & ::@'
        assert box.jj("log", "--no-graph", "-r", request, "-T",
                      'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split() == [app, lib]
        assert box.jj("log", "--no-graph", "-r", request, "-T", "conflict", cwd=tree).stdout == "false"
        assert box.jj("file", "show", "-r", request, "lib/l.txt", cwd=tree).stdout == "committed edit\n"
        return

    assert not {"v55_set", "partners", "merge_parents"} & box.record("wa").keys()
    box.land("join", "wa")
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    if case == "fix":
        assert box.jj("file", "show", "-r", "zone/app", "app/b.txt").stdout == "application fix\n"
    assert not any(path.startswith("lib/") for path in box.jj(
        "diff", "--from", app, "--to", "zone/app", "--name-only").stdout.splitlines())
    if case == "empty-merge":
        assert box.jj("log", "--no-graph", "-r", "zone/app", "-T",
                      'parents.map(|c| c.commit_id()).join(" ")').stdout.split() == [app]
