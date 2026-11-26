"""Set-member joins wait for G1 on the partner merge."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change
shared_partner_commit = sets_setup.shared_partner_commit


@pytest.mark.parametrize("g1_fails", [True, False], ids=["g1-fails", "g1-passes"])
def test_join_waits_for_g1_on_partner_merge(set_with_lib_change, g1_fails):
    box, app, lib = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.returncode == 3
    assert box.commit_id("zone/app") == app

    if g1_fails:
        (tree / "app/a.txt").write_text("application fix\n")
        box.jj("commit", "-m", "application fix", cwd=tree)
        retry = box.land("join", "wa", expected=3)
        assert retry.returncode == 3
        assert box.commit_id("zone/app") == app
        fix = box.commit_id('description(substring:"application fix") & ::@', cwd=tree)
        fix_parents = box.jj("log", "--no-graph", "-r", f"parents({fix})",
                             "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert len(fix_parents) == 1
        assert fix_parents[0] != lib
        parents = box.jj("log", "--no-graph", "-r", "parents(@)",
                         "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert len(parents) == 2
        assert set(parents) == {fix, lib}
        return

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    new_app = box.commit_id("zone/app")
    assert new_app != app
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("diff", "-r", "zone/app", "--name-only").stdout == "app/a.txt\n"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""
    assert box.commit_id("zone/lib") == lib
    assert not tree.exists()
    assert not (box.land_dir / "wo" / "wa.json").exists()
    record = box.record("wa", "retired.json")
    assert record["joined"]
    assert record["removed_by"] == "join"
    assert record["merge_parents"] == [new_app, lib]


def test_join_judges_each_partner_delta(sandbox):
    box = sandbox
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    initial = box.cut("initial")
    (initial / "app/a.txt").write_text("initial app change\n")
    box.jj("commit", "-m", "initial app change", cwd=initial)
    box.land("join", "initial")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    tree = box.cut("wa")
    app = box.commit_id("zone/app")
    lib = box.commit_id("zone/lib")
    other = box.commit_id("zone/other")
    assert other == box.seed
    assert box.jj("log", "--no-graph", "-r", "zone/other & ::zone/app", "-T", "commit_id").stdout == other
    assert box.jj("log", "--no-graph", "-r", "zone/lib & ::zone/app", "-T", "commit_id").stdout == ""
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.returncode == 3
    assert first.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app

    (tree / "app/a.txt").write_text("later staged change\n")
    box.git("add", "app/a.txt", cwd=tree)
    refused = box.land("join", "wa", expected=5)
    assert "uncommitted changes" in refused.stderr
    assert box.commit_id("zone/app") == app
    (tree / "app/a.txt").write_text("application change\n")
    box.git("add", "app/a.txt", cwd=tree)

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.commit_id("zone/app") != app
    assert box.commit_id("zone/lib") == lib
    assert box.commit_id("zone/other") == other
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"


@pytest.mark.parametrize("cut_before_set", [False, True], ids=["member-cut-in-set", "restamped-plain-folder"])
def test_join_with_duplicate_partner_commits(shared_partner_commit, cut_before_set):
    box, app, lib = shared_partner_commit
    if cut_before_set:
        tree = box.cut("wa")
    box.land("set", "S", "lib:wl", "app:wa", "other:wo")
    if not cut_before_set:
        tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    assert moved.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.commit_id("zone/app") != app
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
