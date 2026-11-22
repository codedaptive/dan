"""Landing-set naming and request stages through real jj and the land CLI."""
import importlib
import json
from pathlib import Path
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
_root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_root / "tests/integration"))
_helpers = setup.load_entry("sets_stage12_sandbox", _root / "tests/integration/test_land_v55_real.py", run=None)
repository_seed = _helpers.repository_seed
sandbox = _helpers.sandbox
pytestmark = _helpers.pytestmark


@pytest.fixture
def set_with_lib_change(sandbox):
    box = sandbox
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    app = box.commit_id("zone/app")
    lib = box.commit_id("zone/lib")
    assert app != lib
    box.land("set", "S", "lib:wl", "app:wa")
    return box, app, lib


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
    parents = box.jj("log", "--no-graph", "-r", "parents(@)",
                     "-T", 'commit_id ++ "\\n"', cwd=tree).stdout.splitlines()
    assert len(parents) == 2
    assert set(parents) == {app, lib}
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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
