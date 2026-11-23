"""Landing-set G4 and squash through real jj workspaces."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
sandbox = sets_setup.g4_sandbox


@pytest.mark.parametrize("fails,exit_code", [(False, 0), (True, 3)], ids=["pass", "fail"])
def test_zit_runs_on_merge_and_restores_zone_folder(sandbox, fails, exit_code):
    box = sandbox
    zone = box.team / "zwt/lib"
    partner = box.commit_id("zone/app")
    own = box.commit_id("zone/lib")
    if fails:
        (box.root / "fail-zit").write_text("fail\n")
    box.land("zit", "lib", expected=exit_code)
    receipt = json.loads((box.root / "zit-receipt.json").read_text())
    assert receipt["cwd"] == str(zone)
    assert receipt["app"] == "app change\n"
    assert receipt["lib"] == "lib change\n"
    assert set(receipt["parents"]) == {own, partner}
    assert box.jj("log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"', cwd=zone).stdout.splitlines() == [own]
    sparse = box.jj("sparse", "list", cwd=zone).stdout.splitlines()
    assert not any(path == "app" or path.startswith("app/") for path in sparse)
    sets = json.loads((box.land_dir / "v55-sets.json").read_text())
    if fails:
        assert "lib" not in sets["S"]["g4"]
    else:
        assert sets["S"]["g4"]["lib"]["partners"] == {"app": partner}
        assert sets["S"]["g4"]["lib"]["trees"] == {
            "app": box.git("rev-parse", f"{partner}^{{tree}}").stdout.strip()
        }


@pytest.mark.parametrize("changed_tree", [False, True], ids=["same-tree-new-commit", "changed-tree"])
def test_squash_requires_g4_again_after_partner_moves(sandbox, changed_tree):
    box = sandbox
    if not changed_tree:
        box.land("zit", "app")
    box.land("zit", "lib")
    before_partner = box.commit_id("zone/app")
    before_tree = box.git("rev-parse", f"{before_partner}^{{tree}}").stdout.strip()
    if changed_tree:
        box.land("wo-cut", "app", "next")
        app = box.team / "wo/app/next"
        (app / "app/b.txt").write_text("later app change\n")
        box.jj("commit", "-m", "later app change", cwd=app)
        box.land("join", "next")
        box.land("folder-remove", "next")
    else:
        assert box.land("squash", "app", "-m", "app squash").returncode == 0
    after_partner = box.commit_id("zone/app")
    assert after_partner != before_partner
    after_tree = box.git("rev-parse", f"{after_partner}^{{tree}}").stdout.strip()
    assert (after_tree != before_tree) == changed_tree
    if changed_tree:
        before_lib = box.commit_id("zone/lib")
        bookmarks = box.jj("bookmark", "list").stdout
        held = box.land("squash", "lib", "-m", "lib squash", expected=3)
        assert "a partner zone moved since G4; run zit again" in held.stderr
        assert box.commit_id("zone/lib") == before_lib
        assert box.jj("bookmark", "list").stdout == bookmarks
        box.land("zit", "lib")
    assert box.land("squash", "lib", "-m", "lib squash").returncode == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", __file__]))
