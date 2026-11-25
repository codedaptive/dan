"""Owned wildcard matching against the zone tip's files."""
import importlib
import sys
from pathlib import Path

import pytest

setup = importlib.import_module("land-v55-setup")
module = setup.load_entry("owned_glob_matches_unit", Path(__file__).resolve().parents[2] /
                          "bin/land_v55/owned_glob_matches.py", run=None)


@pytest.mark.parametrize("owns, paths, expected", [
    pytest.param(["bin/land_v55/[!s]*"],
                 ["bin/land_v55/cmd_zit.py", "bin/land_v55/session/x.py", "bin/land_v55/session"],
                 ["bin/land_v55/cmd_zit.py"], id="bracket-negation"),
    pytest.param(["tests/x/test_*"], ["tests/x/test_a.py", "tests/x/sub/test_b.py"],
                 ["tests/x/test_a.py"], id="star-stays-in-component"),
    pytest.param(["*/integration/test_*"], ["zone/integration/test_a.py", "v2/integration/test_b.py"],
                 ["zone/integration/test_a.py", "v2/integration/test_b.py"], id="first-component-wildcard"),
    pytest.param(["tests/x/test_a.py"], ["tests/x/test_a.py"], [], id="plain-entry"),
    pytest.param(["tests/x/test_*", "tests/x/*"], ["tests/x/test_b.py", "tests/x/test_a.py", "tests/x/test_b.py"],
                 ["tests/x/test_b.py", "tests/x/test_a.py"], id="deduplicate-listing-order"),
    pytest.param(["tests/x/*"], ["tests/x/.hidden.py", "tests/x/a.py"],
                 ["tests/x/a.py"], id="star-excludes-dot"),
    pytest.param(["tests/x/.*"], ["tests/x/.hidden.py"], ["tests/x/.hidden.py"], id="explicit-dot"),
])
def test_owned_glob_matches(owns, paths, expected):
    assert module.owned_glob_matches(owns, paths) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
