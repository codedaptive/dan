"""Landing sets through the CLI and a disposable real jj repository."""
import importlib
import json
import sys

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
prepared = importlib.import_module("land-v55-sets-squashed").landing_prepared


@pytest.mark.parametrize("case", ["whole", "partial", "named"], ids=["ordered", "unapproved-partner", "named-alone"])
def test_land_change_set(prepared, case):
    box, changes = prepared
    box.land("approve", *changes["app"])
    if case == "whole":
        box.land("approve", *changes["lib"])
    before = box.git("rev-parse", "integration").stdout.strip()
    if case == "named":
        result = box.land("land-change", changes["app"][0], expected=2)
        assert "the set lands whole: land-change --all" in result.stderr
        assert box.git("rev-parse", "integration").stdout.strip() == before
        return
    result = box.land("land-change", "--all")
    if case == "partial":
        assert "nothing to land: no approved squash waits" in result.stdout
        assert box.git("rev-parse", "integration").stdout.strip() == before
        assert not (box.land_dir / "v55-landing.json").exists()
        return
    members = json.loads((box.land_dir / "v55-landing.json").read_text())["batch"]
    assert [m["zone"] for m in members] == ["lib", "app"]
    assert [m["change_id"] for m in members] == [changes["lib"][0], changes["app"][0]]
    assert [m["v55_set"] for m in members] == ["S", "S"]
    assert box.git("rev-parse", f'{members[0]["position"]}^1').stdout.strip() == before
    assert box.git("rev-parse", f'{members[1]["position"]}^1').stdout.strip() == members[0]["position"]
    assert box.git("rev-parse", "integration").stdout.strip() == members[1]["position"]
    assert box.git("show", "integration:lib/l.txt").stdout == "lib work\n"
    assert box.git("show", "integration:app/a.txt").stdout == "app work\n"


def test_conflict_returns_whole_set_and_lands_other_squash(prepared):
    box, changes = prepared
    box.jj("new", box.seed)
    (box.repo / "app/a.txt").write_text("integration competing edit\n")
    box.jj("commit", "-m", "integration side")
    box.jj("bookmark", "set", "integration", "-r", "@-")
    box.land("accept-positions")
    before = box.git("rev-parse", "integration").stdout.strip()
    for zone in ("lib", "app", "web"):
        box.land("approve", *changes[zone])
    result = box.land("land-change", "--all")
    assert f'conflicted {changes["app"][0]}: back to zone/app' in result.stdout
    assert any(changes["lib"][0] in line and "zone/lib" in line for line in result.stdout.splitlines())
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    members = record.get("batch", [record])
    assert [m["change_id"] for m in members] == [changes["web"][0]]
    assert box.git("rev-parse", "integration^1").stdout.strip() == before
    assert box.git("show", "integration:app/a.txt").stdout == "integration competing edit\n"
    assert box.git("show", "integration:lib/l.txt").stdout == "dependency\n"
    assert box.git("show", "integration:other/hidden.txt").stdout == "web work\n"


def test_failed_verdict_returns_whole_set_without_publishing(prepared):
    box, changes = prepared
    for zone in ("lib", "app"):
        box.land("approve", *changes[zone])
    base = box.git("rev-parse", "main").stdout.strip()
    box.land("land-change", "--all")
    members = json.loads((box.land_dir / "v55-landing.json").read_text())["batch"]
    assert [m["change_id"] for m in members] == [changes["lib"][0], changes["app"][0]]
    result = box.land("land-verdict", "fail", "--failure", "lib/l.txt:1 broke")
    for zone in ("lib", "app"):
        assert any(line.startswith(f'failed {changes[zone][0]}:') and f"zone/{zone}" in line
                   for line in result.stdout.splitlines())
    assert box.git("rev-parse", "integration").stdout.strip() == base
    assert box.git("rev-parse", "main").stdout.strip() == base
    assert box.git("show", "main:lib/l.txt").stdout == "dependency\n"
    assert box.git("show", "main:app/a.txt").stdout == "app seed\n"
    assert not (box.land_dir / "v55-landing.json").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
