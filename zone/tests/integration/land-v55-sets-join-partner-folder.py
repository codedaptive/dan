"""Set-member joins include eligible unjoined partner work in the G1 merge."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


@pytest.mark.parametrize("case", ["partner-folder", "own-fix", "partner-fix-on-joiner"])
def test_join_with_open_partner_folder(set_with_lib_change, case):
    box, app, lib = set_with_lib_change
    box.land("wo-cut", "lib", "wl")
    partner = box.team / "wo/lib/wl"
    (partner / "lib/l.txt").write_text("partner folder change\n")
    box.jj("commit", "-m", "partner folder change", cwd=partner)
    partner_commit = box.commit_id('@-', cwd=partner)

    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.returncode == 3
    assert box.commit_id("zone/app") == app

    if case == "own-fix":
        (tree / "app/a.txt").write_text("application fix\n")
        box.jj("commit", "-m", "application fix", cwd=tree)
        retry = box.land("join", "wa", expected=3)
        assert retry.returncode == 3
        assert box.commit_id("zone/app") == app
        fix = box.commit_id('description(substring:"application fix") & ::@', cwd=tree)
        fix_parents = box.jj("log", "--no-graph", "-r", f"parents({fix})", "-T",
                             'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert partner_commit not in fix_parents
        parents = box.jj("log", "--no-graph", "-r", "parents(@)", "-T",
                         'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
        assert set(parents) == {fix, partner_commit}
        return

    if case == "partner-fix-on-joiner":
        app_tip = box.commit_id('description(substring:"application change") & ::@', cwd=tree)
        moved = box.land("join", "wl", expected=3)
        assert moved.returncode == 3
        partner_parents = box.jj("log", "--no-graph", "-r", "parents(@)", "-T",
                                 'commit_id ++ "\\n"', cwd=partner).stdout.splitlines()
        assert app_tip in partner_parents
        (partner / "lib/l.txt").write_text("partner fix on joiner\n")
        box.jj("commit", "-m", "partner fix", cwd=partner)
        # G1 leaves its record at the folder's root; the partner's join rewrote the partner commit under this merge.
        (tree / ".test-record-g1.json").write_text("{}\n")

    assert (tree / "lib/l.txt").read_text() == "partner folder change\n"
    joined = box.land("join", "wa", expected=0)
    assert joined.returncode == 0
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("diff", "-r", "zone/app", "--name-only").stdout == "app/a.txt\n"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    assert box.jj("log", "--no-graph", "-r", f"{partner_commit} & ::zone/app", "-T", "commit_id").stdout == ""
    assert box.commit_id("zone/lib") == lib
    assert partner.exists()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
