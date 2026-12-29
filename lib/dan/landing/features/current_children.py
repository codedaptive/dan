from __future__ import annotations


def current_children(feature: dict) -> list[dict]:
    """The feature's children that no later attempt has superseded (feature["current"], as FeatureStore reads it)."""
    superseded = feature.get("current", {})
    return [child for child in feature["children"] if child["id"] not in superseded]
