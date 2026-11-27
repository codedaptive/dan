"""Set-member join after the partner's zone commit is rewritten."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
