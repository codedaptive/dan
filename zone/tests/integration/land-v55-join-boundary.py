"""A rebased request records the zone commit beneath its own work, and does not count a zone commit its folder was moved
onto outside join as its own."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


def test_join_records_rebased_zone_boundary(sandbox):
    box = sandbox
    r = box.cut("R")
    s = box.cut("S")
    initial = box.commit_id("zone/app")
    (r / "app/a.txt").write_text("request R\n")
    box.jj("commit", "-m", "A", cwd=r)
    (s / "app/b.txt").write_text("request S\n")
    box.jj("commit", "-m", "B", cwd=s)
    assert box.land("join", "S").stdout == "joined S: zone/app\n"
    s_tip = box.commit_id("zone/app")
    assert s_tip != initial
    assert box.land("join", "R", expected=3).stdout.startswith("moved R:")
    assert box.record("R").get("zone_boundary") == s_tip
    assert box.land("join", "R").stdout == "joined R: zone/app\n"
    r_tip = box.commit_id("zone/app")
    assert box.record("R", "retired.json").get("zone_boundary") == s_tip
    assert r_tip != s_tip
    commits = box.jj("log", "--no-graph", "-r", f"{s_tip}..zone/app", "-T",
                     'commit_id ++ "\\t" ++ description.first_line() ++ "\\n"').stdout.splitlines()
    assert commits == [f"{r_tip}\tA"]
    r = box.cut("R")
    assert box.record("R")["base"] == r_tip
    (r / "app/d.txt").write_text("request R rework\n")
    box.jj("commit", "-m", "D", cwd=r)
    t = box.cut("T")
    (t / "app/c.txt").write_text("request T\n")
    box.jj("commit", "-m", "C", cwd=t)
    assert box.land("join", "T").stdout == "joined T: zone/app\n"
    t_tip = box.commit_id("zone/app")
    assert box.land("join", "R", expected=3).stdout.startswith("moved R:")
    assert box.record("R").get("zone_boundary") == t_tip
    assert box.land("join", "R").stdout == "joined R: zone/app\n"
    assert box.record("R", "retired.json").get("zone_boundary") == t_tip
    commits = box.jj("log", "--no-graph", "-r", f"{t_tip}..zone/app", "-T",
                     'description.first_line() ++ "\\n"').stdout.splitlines()
    assert commits == ["D"]


def test_join_does_not_count_intervening_zone_commit_as_own(sandbox):
    box = sandbox
    r = box.cut("R")
    base = box.record("R")["base"]
    t = box.cut("T")
    (t / "app/c.txt").write_text("request T\n")
    box.jj("commit", "-m", "C", cwd=t)
    assert box.land("join", "T").stdout == "joined T: zone/app\n"
    t_tip = box.commit_id("zone/app")
    (r / "app/a.txt").write_text("request R\n")
    box.jj("commit", "-m", "A", cwd=r)
    # R's folder was moved onto the newer zone commit outside join.
    box.jj("rebase", "-b", "@-", "-o", "zone/app", cwd=r)
    assert box.land("join", "R").stdout == "joined R: zone/app\n"
    assert not r.exists()
    boundary = box.record("R", "retired.json")["zone_boundary"]
    own = box.jj("log", "--no-graph", "-r", f"{boundary}..zone/app", "-T",
                 'description.first_line() ++ "\\n"').stdout.splitlines()
    assert boundary == t_tip, f"base={base}, boundary={boundary}, zone={t_tip}, own={own!r}"
    assert own == ["A"]


def test_set_member_records_boundary_on_moved_and_joined(set_with_lib_change):
    box, _, lib = set_with_lib_change
    other = box.cut("other")
    (other / "app/b.txt").write_text("shared zone change\n")
    box.jj("commit", "-m", "X", cwd=other)
    x = box.commit_id("@-", cwd=other)
    box.jj("new", lib, x, "-m", "M", cwd=other)
    merge = box.commit_id("@", cwd=other)
    box.jj("bookmark", "set", "zone/lib", "-r", merge, cwd=other)
    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    box.jj("bookmark", "set", "zone/app", "-r", x, cwd=other)
    boundary = box.commit_id("zone/app")
    assert box.land("join", "wa", expected=3).stdout.startswith("moved wa:")
    assert box.record("wa")["zone_boundary"] == boundary
    assert box.land("join", "wa").stdout == "joined wa: zone/app\n"
    own_tip = box.commit_id("zone/app")
    assert box.record("wa", "retired.json")["zone_boundary"] == boundary
    tree = box.cut("wa")
    assert box.record("wa")["base"] == own_tip
    (tree / "app/c.txt").write_text("application rework\n")
    box.jj("commit", "-m", "rework", cwd=tree)
    assert box.land("join", "wa", expected=3).stdout.startswith("moved wa:")
    assert box.record("wa")["zone_boundary"] == own_tip
    assert box.land("join", "wa").stdout == "joined wa: zone/app\n"
    assert box.record("wa", "retired.json")["zone_boundary"] == own_tip


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
