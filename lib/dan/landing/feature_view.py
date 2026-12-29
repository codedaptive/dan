from typing import NamedTuple

from dan.landing.feature_child import FeatureChild


class FeatureView(NamedTuple):
    ok: bool
    parent: str
    children: tuple[FeatureChild, ...]
    parent_ready: bool
