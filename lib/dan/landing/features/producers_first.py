from __future__ import annotations


def producers_first(features: dict, change_ids: list[str]) -> list[str]:
    """change_ids with each squash after those holding its children's producers (SPEC v5.5 §17A step 4), else in the
    order given. Squashes that need each other land in the same batch, so the first of them in that order goes first."""
    producers = {change_id: set() for change_id in change_ids}
    for feature in features.values():
        held = {child["id"]: child.get("change_id") for child in feature["children"]}
        current = feature.get("current", {})
        for child in feature["children"]:
            consumer = child.get("change_id")
            if consumer in producers:
                needed = {held.get(current.get(name, name)) for name in child.get("dependencies", ())}
                producers[consumer] |= needed & (producers.keys() - {consumer})
    order, left = [], list(change_ids)
    while left:
        ready = next((change_id for change_id in left if producers[change_id].isdisjoint(left)), left[0])
        left.remove(ready)
        order.append(ready)
    return order
