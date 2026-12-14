import importlib
import json


setup = importlib.import_module("land-v55-fixes-on-main-setup")
cl = setup.cl
no_seat = setup.no_seat
world = setup.world
pytestmark = setup.pytestmark


def test_publish_closes_only_fixes_on_landed_commit(world):
    world.work("a", "first")
    change, first = world.squash("a", "f#1")
    world.land(change, first)
    world.work("a", "rework")
    reworked_change, reworked = world.squash("a", "f#2")
    assert reworked_change == change
    assert reworked != first
    output = world.publish(change)
    assert world.finding("f#1")["state"] == "closed"
    assert world.finding("f#1")["fixed_by"] == change
    assert world.finding("f#2")["state"] == "open"
    assert f"closed f#1 (fixed by {change})" in output
    assert "closed f#2" not in output


def test_leftover_does_not_close_unpublished_commit(world):
    world.work("a", "unpublished")
    change, commit = world.squash("a", "f#3")
    with (world.team.dir / cl.PUBLISHED_FILE).open("a") as rows:
        rows.write(json.dumps({"change_id": change, "commit": world.base}) + "\n")
    world.work("b", "other")
    other, other_commit = world.squash("b")
    world.land(other, other_commit)
    output = world.publish(other)
    assert commit not in world.command(world.repo, "git", "rev-list", "main").splitlines()
    assert world.finding("f#3")["state"] == "open"
    assert "closed f#3" not in output


def test_moved_squash_closes_its_fixes(world):
    world.work("a", "move-me")
    change, original = world.squash("a", "f#4")
    world.work("b", "publish-first")
    other, other_commit = world.squash("b")
    world.land(other, other_commit)
    world.publish(other)
    moved = world.command(world.repo, "git", "rev-parse", "refs/wuji/squash/a")
    assert moved != original
    world.land(change, moved)
    output = world.publish(change)
    assert world.finding("f#4")["state"] == "closed"
    assert world.finding("f#4")["fixed_by"] == change
    assert f"closed f#4 (fixed by {change})" in output
