"""Cut a new folder in a set member after its squash and after publication."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
sandbox = sets_setup.g4_sandbox


@pytest.mark.parametrize("state", ["open", "published"])
def test_wo_cut_after_set_member_squash(sandbox, state):
    box = sandbox
    box.land("zit", "app")
    _, app_change, app_squash = box.land("squash", "app", "-m", "app squash").stdout.split()
    if state == "published":
        box.land("zit", "lib")
        _, lib_change, lib_squash = box.land("squash", "lib", "-m", "lib squash").stdout.split()
        box.land("approve", app_change, app_squash)
        box.land("approve", lib_change, lib_squash)
        box.land("land-change", "--all")
        box.land("land-verdict", "pass")

    app = box.commit_id("zone/app")
    lib = box.commit_id("zone/lib")
    wo = "after-open" if state == "open" else "after-publish"
    tree = box.cut(wo)
    parents = box.jj("log", "--no-graph", "-r", "@", "-T",
                     'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
    assert parents == ([app, lib] if state == "open" else [app])
    sets = box.land_dir / "v55-sets.json"
    if state == "open":
        assert (tree / "lib/l.txt").read_text() == "lib change\n"
        assert "S" in json.loads(sets.read_text())
    else:
        assert "v55_set" not in box.record(wo)
        (tree / "app/b.txt").write_text("new work after publication\n")
        box.jj("commit", "-m", "new work", cwd=tree)
        box.land("join", wo)
        result = box.land("squash", "app", "-m", "new work")
        assert "a partner zone moved since G4" not in result.stderr
        assert "S" not in json.loads(sets.read_text())


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
