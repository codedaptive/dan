"""Set-member joins wait for G1 on the partner merge."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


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
    parents = box.jj("log", "--no-graph", "-r", "parents(@)",
                     "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
    assert len(parents) == 2
    assert set(parents) == {new_app, lib}
    record = box.record("wa")
    assert record["joined"]
    assert record["merge_parents"] == [new_app, lib]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
