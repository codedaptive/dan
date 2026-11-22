"""Landing-set members squash after both pass G4."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
sandbox = sets_setup.g4_sandbox


@pytest.mark.parametrize(
    "squash_app_first,leave_merge",
    [(False, False), (False, True), (True, True)],
    ids=["sequential", "partner-folder-left-on-g4-merge", "squashed-partner-folder-on-g4-merge"],
)
def test_both_g4_members_squash(sandbox, squash_app_first, leave_merge):
    box = sandbox
    box.land("zit", "app", expected=0)
    box.land("zit", "lib", expected=0)
    if squash_app_first:
        result = box.land("squash", "app", "-m", "app squash", expected=0)
        assert any(line.startswith("squash ") for line in result.stdout.splitlines())
    if leave_merge:
        box.jj(
            "new", box.commit_id("zone/app"), box.commit_id("zone/lib"),
            cwd=box.team / "zwt/app",
        )
    for zone in (("lib",) if squash_app_first else ("lib", "app")):
        result = box.land("squash", zone, "-m", f"{zone} squash", expected=0)
        assert any(line.startswith("squash ") for line in result.stdout.splitlines())


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", __file__]))
