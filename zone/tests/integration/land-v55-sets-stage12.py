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


@pytest.mark.parametrize("missing_fields", [False, True], ids=["named-after-cut", "record-missing-fields"])
def test_join_named_after_cut(sandbox, missing_fields):
    box = sandbox
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    app, lib = box.commit_id("zone/app"), box.commit_id("zone/lib")
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    box.land("set", "S", "lib:wl", "app:wa")
    if missing_fields:
        path = box.land_dir / "wo/wa.json"
        record = json.loads(path.read_text())
        for key in ("v55_set", "partners", "merge_parents"):
            record.pop(key, None)
        path.write_text(json.dumps(record))

    moved = box.land("join", "wa", expected=3)
    assert moved.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app
    record = box.record("wa")
    assert record["v55_set"] == "S"
    assert record["partners"] == ["lib"]
    request = box.commit_id('description(substring:"application change") & ::@', cwd=tree)
    assert record["merge_parents"] == [app, lib]
    parents = box.jj("log", "--no-graph", "-r", "@", "-T",
                     'parents.map(|c| c.commit_id()).join(" ")', cwd=tree).stdout.split()
    assert parents == [request, lib]
    assert (tree / "app/a.txt").read_text() == "application change\n"
    assert (tree / "lib/l.txt").read_text() == "updated library\n"
    joined = box.land("join", "wa")
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert box.jj("log", "--no-graph", "-r", f"{lib} & ::zone/app", "-T", "commit_id").stdout == ""


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
