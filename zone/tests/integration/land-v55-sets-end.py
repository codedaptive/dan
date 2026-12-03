"""Ending a set, or naming it again without a zone, releases its departed request folders; one whose edits conflict
stays stamped with the set's name."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark


@pytest.mark.parametrize("case", ["end", "drop-zone", "edits", "plain-edits", "conflict", "held"])
def test_set_releases_departed_folders(sandbox, case):
    box = sandbox
    if case == "drop-zone":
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
    members = ["lib:wl", "app:wa"]
    if case == "drop-zone":
        members.append("other:wo")
    box.land("set", "S", *members)
    tree = box.cut("wa")
    if case == "drop-zone":
        box.land("wo-cut", "lib", "wl")
    elif case == "end":
        (tree / "app/a.txt").write_text("application change\n")
        box.jj("commit", "-m", "application change", cwd=tree)
        moved = box.land("join", "wa", expected=3)
        assert moved.stdout.startswith("moved wa:")
        request = box.commit_id('description(substring:"application change") & ::@', cwd=tree)
    elif case in ("edits", "conflict"):
        edited = tree / ("lib/l.txt" if case == "conflict" else "app/a.txt")
        edited.write_text("uncommitted edit\n")
    elif case == "held":
        box.land("wo-hold", "wa", "--because", "x")
        assert box.record("wa")["held"]["because"] == "x"

    parents = box.jj("log", "--no-graph", "-r", "@", "-T",
                     'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
    assert len(parents) >= 2
    if case == "end":
        assert parents == [request, lib]
    else:
        request = parents[0]
    if case == "plain-edits":
        box.jj("new", request, cwd=tree)
        edited = tree / "app/a.txt"
        edited.write_text("uncommitted edit\n")

    if case == "drop-zone":
        box.land("set", "S", "lib:wl", "other:wo")
    else:
        result = box.land("set", "S", "--end")

    if case == "conflict":
        assert "S" not in json.loads((box.land_dir / "v55-sets.json").read_text())
        assert box.record("wa")["v55_set"] == "S"
        assert edited.read_text() == "uncommitted edit\n"
        assert box.jj("log", "--no-graph", "-r", "@", "-T",
                      'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split() == parents
        assert box.jj("log", "--no-graph", "-r", "@", "-T", "conflict", cwd=tree).stdout == "false"
        assert any(line.startswith("set S: wa stays stamped") and str(tree) in line and "conflict" in line
                   for line in result.stdout.splitlines())
        return

    assert not {"v55_set", "partners", "merge_parents"} & box.record("wa").keys()
    assert box.jj("log", "--no-graph", "-r", "@", "-T",
                  'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split() == [request]
    if case in ("edits", "plain-edits"):
        assert edited.read_text() == "uncommitted edit\n"
        assert box.jj("log", "--no-graph", "-r", "@", "-T", "conflict", cwd=tree).stdout == "false"
        return
    assert box.jj("diff", "-r", "@", "--name-only", cwd=tree).stdout == ""
    if case == "held":
        return
    if case == "drop-zone":
        assert box.record("wl")["v55_set"] == "S"
        assert box.record("wl")["partners"] == ["other"]
    else:
        box.land("join", "wa")
        assert box.commit_id("zone/app") == request
        assert box.jj("log", "--no-graph", "-r", "zone/app", "-T",
                      'parents.map(|c| c.commit_id()).join(" ")').stdout.split() == [app]
        assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""
        assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout != "updated library\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
