"""Landing-set naming and request stages through real jj and the land CLI."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


def test_set_records_members_in_order_and_ends(sandbox):
    box = sandbox
    box.land("set", "S", "lib:wl", "app:wa")
    sets = box.land_dir / "v55-sets.json"
    assert json.loads(sets.read_text())["S"]["members"] == [
        {"zone": "lib", "wo": "wl"}, {"zone": "app", "wo": "wa"},
    ]
    box.land("set", "S", "--end")
    assert not sets.exists() or "S" not in json.loads(sets.read_text())


def test_wo_cut_creates_partner_merge_and_records_it(set_with_lib_change):
    box, app, lib = set_with_lib_change
    tree = box.cut("wa")
    # In order: the member's own zone first, then the partner (SPEC v5.5 §17 step 2).
    parents = box.jj("log", "--no-graph", "-r", "@",
                     "-T", 'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout
    assert parents == f"{app} {lib}"
    assert (tree / "lib/l.txt").read_text() == "updated library\n"
    record = box.record("wa")
    assert record["v55_set"] == "S"
    assert record["partners"] == ["lib"]
    assert record["merge_parents"] == [app, lib]


def test_join_rebases_only_request_and_restores_partner_merge(set_with_lib_change):
    box, app, lib = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    result = box.land("join", "wa")
    assert result.stdout == "joined wa: zone/app; G1 runs again on the merge with zone/lib\n"
    new_app = box.commit_id("zone/app")
    assert new_app != app
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("diff", "-r", "zone/app", "--name-only").stdout == "app/a.txt\n"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app",
                  "-T", "commit_id").stdout == ""
    assert box.commit_id("zone/lib") == lib
    parents = box.jj("log", "--no-graph", "-r", "parents(@)",
                     "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
    assert len(parents) == 2
    assert set(parents) == {new_app, lib}
    record = box.record("wa")
    assert record["joined"]
    assert record["merge_parents"] == [new_app, lib]


@pytest.mark.parametrize(
    "staged_content",
    [
        pytest.param("later staged change\n", id="new-content"),
        pytest.param("app seed\n", id="restored-to-seed"),
    ],
)
def test_join_refuses_staged_own_edit_in_set_member(set_with_lib_change, staged_content):
    box, app, _ = set_with_lib_change
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    (tree / "app/a.txt").write_text(staged_content)
    box.git("add", "app/a.txt", cwd=tree)
    result = box.land("join", "wa", expected=5)
    assert "uncommitted changes" in result.stderr
    assert box.commit_id("zone/app") == app


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
