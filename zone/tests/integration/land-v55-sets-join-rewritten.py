"""Set-member join after the partner's zone commit is rewritten."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


def test_join_after_partner_commit_rewritten(set_with_lib_change):
    box, app, old_lib = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    box.jj("describe", "-r", "zone/lib", "-m", "rewritten library change")
    new_lib = box.commit_id("zone/lib")
    assert new_lib != old_lib

    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    assert moved.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app
    request = box.commit_id('description(substring:"application change") & ::@', cwd=tree)
    parents = box.jj("log", "--no-graph", "-r", "parents(@)",
                     "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
    assert set(parents) == {request, new_lib}
    assert len(parents) == 2

    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    new_app = box.commit_id("zone/app")
    assert new_app != app
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    for lib in (old_lib, new_lib):
        assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""
    assert box.commit_id("zone/lib") == new_lib
    assert box.record("wa", "retired.json")["merge_parents"] == [new_app, new_lib]


@pytest.mark.parametrize("case", ["one-partner", "own-staged-edit", "in-reach-rewrite", "rename-out-of-reach"])
def test_join_after_partner_content_rewritten(set_with_lib_change, case):
    box, _, _ = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    assert moved.stdout.startswith("moved wa:")

    box.jj("edit", "zone/lib")
    if case == "rename-out-of-reach":
        (box.repo / "app/b.txt").rename(box.repo / "lib/b.txt")
    else:
        partner_path = "app/partner.txt" if case == "in-reach-rewrite" else "lib/extra.txt"
        (box.repo / partner_path).write_text("new partner content\n")
    box.jj("new", "zone/app")
    box.jj("status", cwd=tree)
    if case == "rename-out-of-reach":
        assert "D  app/b.txt" in box.git("status", "--porcelain", "--no-renames", cwd=tree).stdout.splitlines()
    else:
        assert f"A  {partner_path}" in box.git("status", "--porcelain", cwd=tree).stdout.splitlines()
    if case in ("in-reach-rewrite", "rename-out-of-reach"):
        app = box.commit_id("zone/app")
        moved = box.land("join", "wa", expected=3)
        assert moved.returncode == 3
        assert moved.stdout.startswith("moved wa:")
        assert box.commit_id("zone/app") == app
        joined = box.land("join", "wa")
        assert joined.returncode == 0
        assert joined.stdout == "joined wa: zone/app\n"
        partner = "app/partner.txt" if case == "in-reach-rewrite" else "lib/b.txt"
        assert partner not in box.jj("file", "list", "-r", "zone/app").stdout.splitlines()
    elif case == "own-staged-edit":
        (tree / "app/a.txt").write_text("own staged edit\n")
        box.git("add", "app/a.txt", cwd=tree)
        refused = box.land("join", "wa", expected=5)
        assert refused.returncode == 5
        assert "uncommitted changes" in refused.stderr
        assert "app/a.txt" in refused.stderr
        assert "lib/extra.txt" not in refused.stderr
    else:
        joined = box.land("join", "wa")
        assert joined.returncode == 0
        assert joined.stdout == "joined wa: zone/app\n"
        assert "lib/extra.txt" not in box.jj("file", "list", "-r", "zone/app").stdout.splitlines()


def test_join_after_partner_content_rewritten_two_partners(sandbox):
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
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    moved = box.land("join", "wa", expected=3)
    assert moved.returncode == 3
    assert moved.stdout.startswith("moved wa:")

    box.jj("edit", "zone/lib")
    (box.repo / "lib/extra.txt").write_text("new partner content\n")
    box.jj("new", "zone/app")
    box.jj("status", cwd=tree)
    assert "A  lib/extra.txt" in box.git("status", "--porcelain", cwd=tree).stdout.splitlines()
    joined = box.land("join", "wa")
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert "lib/extra.txt" not in box.jj("file", "list", "-r", "zone/app").stdout.splitlines()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
