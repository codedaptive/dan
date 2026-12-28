# codechi:test zut
import pytest

from dan.model.patrol import ROUTING, WAKES
from dan.model.wake_list import wake_list


def _items(text):
    return text.rsplit(": ", 1)[1].removesuffix(". ").split(", ")


@pytest.mark.parametrize("kind", WAKES)
def test_patrol_text_wakes(kind):
    assert ROUTING.endswith("Lines: ")
    assert kind in _items(ROUTING[ROUTING.index("BRANCHES:"):].removesuffix("Lines: "))
    assert ROUTING.endswith(wake_list(WAKES) + "Lines: ")


def test_wake_list():
    kinds = ("ALPHA KIND", "IDLE WITH WORK", "BRAND NEW KIND")
    assert _items(wake_list(kinds)) == list(kinds)
