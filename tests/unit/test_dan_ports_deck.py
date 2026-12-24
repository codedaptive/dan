# codechi:test zut
from dataclasses import fields
from pathlib import Path
from typing import get_type_hints

import pytest

from dan.ports.deck import DeckPorts


@pytest.mark.parametrize("kwargs,expected", [
    ({}, Path.cwd()),
    ({"cwd": Path("/x")}, Path("/x")),
])
def test_deck_ports_cwd(kwargs, expected):
    assert fields(DeckPorts)[-1].name == "cwd"
    assert get_type_hints(DeckPorts)["cwd"] is Path
    assert DeckPorts(*(object() for _ in range(10)), **kwargs).cwd == expected
