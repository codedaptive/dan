"""A skipped squash outside a set does not hold an unrelated squash, in real jj."""
import fcntl
import importlib
import json
import sys

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark


def test_skipped_squash_outside_set_lets_later_squash_land(sandbox, monkeypatch):
    box = sandbox
    changes = {}
    for zone, wo, path in (("lib", "wl", "lib/l.txt"), ("app", "wa", "app/a.txt")):
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(f"{zone} work\n")
        box.jj("commit", "-m", wo, cwd=tree)
        box.land("join", wo)
        box.land("folder-remove", wo)
        _, change, commit = box.land("squash", zone, "-m", f"squash {zone}").stdout.split()
        changes[zone] = (change, commit)
    with monkeypatch.context() as clock:
        for second, zone in enumerate(("lib", "app")):
            clock.setattr(sets_setup.helpers.cl, "now", lambda: f"2026-01-01T00:00:0{second}+00:00")
            box.land("approve", *changes[zone])
    with (box.repo / ".jj/codeteam-zit-zone%2Flib.lock").open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        result = box.land("land-change", "--all")
        fcntl.flock(handle, fcntl.LOCK_UN)
    assert f'skipped {changes["lib"][0]}' in result.stdout
    assert f'landed {changes["app"][0]}' in result.stdout
    box.run(["git", "merge-base", "--is-ancestor", changes["lib"][1], "integration"], expected=1)
    box.run(["git", "merge-base", "--is-ancestor", changes["app"][1], "integration"])
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    assert record["change_id"] == changes["app"][0]
    assert "batch" not in record


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
