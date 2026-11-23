"""Landing-set members squash after both pass G4."""
import importlib

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
pytestmark = sets_setup.pytestmark
sandbox = sets_setup.g4_sandbox


@pytest.mark.parametrize(
    "squash_app_first", [False, True],
    ids=["partner-folder-left-on-g4-merge", "squashed-partner-folder-on-g4-merge"],
)
def test_both_g4_members_squash(sandbox, squash_app_first):
    box = sandbox
    box.land("zit", "app", expected=0)
    box.land("zit", "lib", expected=0)
    for index, zone in enumerate(("app", "lib") if squash_app_first else ("lib", "app")):
        if index == (1 if squash_app_first else 0):
            box.jj(
                "new", box.commit_id("zone/app"), box.commit_id("zone/lib"),
                cwd=box.team / "zwt/app",
            )
        if index == 1:
            box.land("zit", zone, expected=0)
        result = box.land("squash", zone, "-m", f"{zone} squash", expected=0)
        assert result.stdout.startswith("squash ")
        assert box.commit_id(f"zone/{zone}") == result.stdout.split()[2]


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", __file__]))
