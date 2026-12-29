"""A feature parent, its children and whether it may land."""
from dataclasses import dataclass

from dan.landing.feature_child import FeatureChild


@dataclass(frozen=True)
class Feature:
    parent: str
    children: tuple[FeatureChild, ...]
    parent_ready: bool
