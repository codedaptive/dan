import pytest

from dan.landing.checks.composition_id import composition_id


@pytest.mark.parametrize("pins,tree,matches", [
    pytest.param(["a:A@1", "b:B@2"], "T", True, id="worked-example"),
    pytest.param(["b:B@2", "a:A@1"], "T", True, id="reverse-pins"),
    pytest.param(["a:A@1", "b:B@2"], "U", False, id="changed-tree"),
    pytest.param(["a:A@1", "b:B@3"], "T", False, id="changed-pin"),
])
def test_composition_id(pins, tree, matches):
    digest = composition_id(pins, tree)
    assert (digest == "490643e3d9c252d2af99d4ce874279f8475918d44f6499e6fa4e81afec617116") is matches
