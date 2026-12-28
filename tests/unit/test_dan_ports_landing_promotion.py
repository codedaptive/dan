# codechi:test zut
from dataclasses import fields
from typing import get_type_hints

import pytest

from dan.ports.landing import LandingPorts
from dan.ports.promotion import PromotionPolicy

NAMES = (
    "files clock zone_tool_path here environment emit stderr python uid "
    "manifest_scope zone_tool find_tool which load_walls exclude_build_dirs graph ting"
).split()


def test_landing_ports_promotion_is_program_wired():
    kwargs = dict.fromkeys(NAMES)
    assert isinstance(LandingPorts(**kwargs), LandingPorts)
    declared = {f.name: f for f in fields(LandingPorts)}
    assert "promotion" in declared
    assert declared["promotion"].init is False
    assert get_type_hints(LandingPorts)["promotion"] is PromotionPolicy
    with pytest.raises(TypeError):
        LandingPorts(**kwargs, promotion=None)


def test_landing_ports_uid_is_optional():
    assert LandingPorts(**dict.fromkeys(NAMES)).uid is None
    assert get_type_hints(LandingPorts)["uid"] == int | None
