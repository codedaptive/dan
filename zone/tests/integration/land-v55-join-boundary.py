"""A rebased request records the zone commit beneath its own work."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark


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
    assert box.record("R").get("zone_boundary") == s_tip
    assert box.land("join", "R").stdout == "joined R: zone/app\n"
    assert box.record("R").get("zone_boundary") == s_tip
    assert r_tip != s_tip
    commits = box.jj("log", "--no-graph", "-r", f"{s_tip}..zone/app", "-T",
                     'commit_id ++ "\\t" ++ description.first_line() ++ "\\n"', cwd=r).stdout.splitlines()
    assert commits == [f"{r_tip}\tA"]
    t = box.cut("T")
    (t / "app/c.txt").write_text("request T\n")
    box.jj("commit", "-m", "C", cwd=t)
    assert box.land("join", "T").stdout == "joined T: zone/app\n"
    assert box.land("join", "R", expected=3).stdout.startswith("moved R:")
    assert box.record("R").get("zone_boundary") == s_tip
    commits = box.jj("log", "--no-graph", "-r", f"{s_tip}..@-", "-T",
                     'commit_id ++ "\\t" ++ description.first_line() ++ "\\n"', cwd=r).stdout.splitlines()
    assert commits == [f"{r_tip}\tA"]
    t_tip = box.commit_id("zone/app")
    (r / "app/d.txt").write_text("request R rework\n")
    box.jj("commit", "-m", "D", cwd=r)
    assert box.land("join", "R", expected=3).stdout.startswith("moved R:")
    assert box.land("join", "R").stdout == "joined R: zone/app\n"
    assert box.record("R").get("zone_boundary") == t_tip
    commits = box.jj("log", "--no-graph", "-r", f"{t_tip}..zone/app", "-T",
                     'description.first_line() ++ "\\n"', cwd=r).stdout.splitlines()
    assert commits == ["D"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
