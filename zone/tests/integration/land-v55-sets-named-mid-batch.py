"""A set named during a landing ends only on its own members' published squashes."""
import importlib
import json

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
sandbox = sets_setup.origin_sandbox


@pytest.mark.parametrize("joined_before", [False, True], ids=["mid-batch", "joined-before"])
def test_set_named_during_landing(sandbox, joined_before):
    box = sandbox
    with box.manifest.open("a") as manifest:
        manifest.write('test = "true"\n')
    members = (("lib", "wl", "ol", "lib/l.txt"), ("app", "wa", "oa", "app/a.txt"))
    for zone, member, older, path in members:
        wo = member if joined_before else older
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(f"{zone} older work\n")
        description = f"work\n\nRequest: {wo}" if joined_before else "older work"
        box.jj("commit", "-m", description, cwd=tree)
        box.land("join", wo)
        _, change, commit = box.land("squash", zone, "-m", f"{zone} squash").stdout.split()
        box.land("approve", change, commit)
    box.land("land-change", "--all")
    box.land("set", "S", "lib:wl", "app:wa")
    result = box.land("land-verdict", "pass")
    assert ("S" not in json.loads((box.land_dir / "v55-sets.json").read_text())) == joined_before
    assert ("set S: ended" in result.stdout) == joined_before
    if joined_before:
        return
    for zone, wo, _, path in members:
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(f"{zone} member work\n")
        box.jj("commit", "-m", "member work", cwd=tree)
        box.land("join", wo, expected=3)
        box.land("join", wo)
    for zone, _, _, _ in members:
        box.land("zit", zone)
        _, change, commit = box.land("squash", zone, "-m", f"{zone} member squash").stdout.split()
        box.land("approve", change, commit)
    box.land("land-change", "--all")
    result = box.land("land-verdict", "pass")
    assert "S" not in json.loads((box.land_dir / "v55-sets.json").read_text())
    assert "set S: ended" in result.stdout


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", __file__]))
