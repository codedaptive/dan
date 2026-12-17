# codechi:test zut
import pytest
from dan.landing.folders.paths import owned_glob_matches


@pytest.mark.parametrize("owns, paths, expected", [
    pytest.param(["lib/dan/landing/[!s]*"],
                 ["lib/dan/landing/cmd_zit.py", "lib/dan/landing/session/x.py", "lib/dan/landing/session"],
                 ["lib/dan/landing/cmd_zit.py"], id="bracket-negation"),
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
    assert owned_glob_matches(owns, paths) == expected
