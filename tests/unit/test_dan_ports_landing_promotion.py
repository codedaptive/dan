# codechi:test zut
from dataclasses import fields
from typing import get_type_hints

import pytest

from dan.model.files import FilePath
from dan.ports.feature_policy import FeaturePolicy
from dan.ports.landing import LandingPorts
from dan.ports.promotion import PromotionPolicy

NAMES = (
    "files clock zone_tool_path here environment emit stderr python uid "
    "manifest_scope zone_tool find_tool which load_walls exclude_build_dirs graph ting"
).split()


@pytest.mark.parametrize(
    ("name", "expected_type"),
    [
        ("promotion", PromotionPolicy),
        ("promotion_store", FilePath),
        ("feature_policy", FeaturePolicy),
    ],
)
def test_landing_ports_promotion_fields_are_not_constructor_arguments(name, expected_type):
    kwargs = dict.fromkeys(NAMES)
    assert isinstance(LandingPorts(**kwargs), LandingPorts)
    declared = {f.name: f for f in fields(LandingPorts)}
    assert name in declared
    assert declared[name].init is False
    assert get_type_hints(LandingPorts)[name] == expected_type
    with pytest.raises(TypeError):
        LandingPorts(**kwargs, **{name: None})


def test_landing_ports_uid_is_optional():
    assert LandingPorts(**dict.fromkeys(NAMES)).uid is None
    assert get_type_hints(LandingPorts)["uid"] == int | None
