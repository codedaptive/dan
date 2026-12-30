# codechi:test zut
from dataclasses import fields
from inspect import Parameter, signature
from pathlib import Path
from typing import Literal, get_type_hints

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


def test_promotion_policy_stored_results_signature():
    method = PromotionPolicy.stored_results
    from dan.model.stored_results import StoredResults
    params = signature(method).parameters
    assert tuple(params) == ("self", "order", "store")
    assert params["order"].kind == Parameter.POSITIONAL_OR_KEYWORD
    assert params["store"].kind == Parameter.KEYWORD_ONLY
    assert params["store"].default is Parameter.empty
    assert get_type_hints(method) == {"order": str, "store": Path, "return": StoredResults}


def test_feature_policy_order_state_signature():
    method = FeaturePolicy.order_state
    params = signature(method).parameters
    assert tuple(params) == ("self", "order", "store")
    assert params["order"].kind == Parameter.POSITIONAL_OR_KEYWORD
    assert params["store"].kind == Parameter.KEYWORD_ONLY
    assert params["store"].default is Parameter.empty
    assert get_type_hints(method) == {"order": str, "store": FilePath,
                                      "return": Literal["open", "closed", "withdrawn", "absent"]}


def test_feature_policy_close_evidence_signature():
    method = FeaturePolicy.close_evidence
    params = signature(method).parameters
    assert tuple(params) == ("self", "order", "store")
    assert params["order"].kind == Parameter.POSITIONAL_OR_KEYWORD
    assert params["store"].kind == Parameter.KEYWORD_ONLY
    assert params["store"].default is Parameter.empty
    assert get_type_hints(method) == {"order": str, "store": FilePath, "return": tuple[str, ...]}


def test_feature_policy_order_signature():
    from dan.model.order_identity import OrderIdentity

    method = FeaturePolicy.order
    params = signature(method).parameters
    assert tuple(params) == ("self", "order", "store")
    assert params["order"].kind == Parameter.POSITIONAL_OR_KEYWORD
    assert params["store"].kind == Parameter.KEYWORD_ONLY
    assert params["store"].default is Parameter.empty
    assert get_type_hints(method) == {"order": str, "store": FilePath, "return": OrderIdentity | None}
