"""A held squash keeps its landing set out while an unrelated squash lands, in real jj."""
import datetime
import importlib
import json
import sys

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
# pytest resolves the imported `prepared` fixture's repository_seed from this module: not dead.
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
prepared = importlib.import_module("land-v55-sets-squashed").skip_prepared


def test_squash_hold_queue_release_and_land(prepared, monkeypatch):
    box, changes = prepared
    monkeypatch.setitem(box.env, "CODETEAM_SESSION", "hold-operator")
    change = changes["app"][0]

    assert box.land("land-hold", change, "--because", "quiet window").stdout.strip() == (
        f"{change}: held (quiet window)"
    )
    hold = json.loads((box.land_dir / "v55-holds.json").read_text())[change]
    assert hold["zone"] == "app"
    assert hold["by"] == "hold-operator"
    assert hold["because"] == "quiet window"
    stamp = datetime.datetime.fromisoformat(hold["at"]).strftime("%m-%d %H:%M")
    assert f"{change}  app  HELD  waits: held by hold-operator {stamp}: quiet window" in box.land("queue").stdout

    assert box.land("land-hold", change, "--release").stdout.strip() == f"{change}: released"
    assert change not in box.land("queue").stdout

    box.land("land-hold", change, "--because", "quiet window")
    box.land("land-change", "--all")
    for zone in ("lib", "app"):
        box.run(["git", "merge-base", "--is-ancestor", changes[zone][1], "integration"], expected=1)
    box.run(["git", "merge-base", "--is-ancestor", changes["web"][1], "integration"])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
