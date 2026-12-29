from __future__ import annotations

from dan.landing.features.current_children import current_children


def feature_unit(features: dict, change_id: str) -> tuple[list[str], set[str], list[str]]:
    """The feature landing change_id belongs to (SPEC v5.5 §17A step 4), from the feature records: (the parents linked
    to it, sorted; the change IDs that land in one batch with it, itself among them; what the features still wait for,
    approvals aside). Features that share a squash are linked. A landed feature links nothing. A squash holding a
    withdrawn child's work waits until remade without it, whatever its feature. No parents means change_id is in no
    open feature and holds no withdrawn work."""
    parents, held_by, changes, waits, todo = set(), set(), {change_id}, [], [change_id]
    while todo:
        current = todo.pop()
        for parent, wait in _withdrawn(features, current) + _superseded(features, current):
            held_by.add(parent)
            waits.append(wait)
        for parent, feature in features.items():
            if parent in parents or "landed" in feature:
                continue
            active = [child for child in current_children(feature) if child["state"] != "withdrawn"]
            if all(child.get("change_id") != current for child in active):
                continue
            parents.add(parent)
            if not feature.get("parent_ready"):
                waits.append(f"feature {parent} is not parent_ready")
            for child in active:
                if "landed" in child:
                    continue
                found = child.get("change_id")
                if found is None:
                    waits.append(f"child {child['id']} has no squash")
                    continue
                if child.get("unread"):
                    waits.append(f"child {child['id']}: its squash's work orders are unread; "
                                 f"squash {child['group']} again")
                if found not in changes:
                    changes.add(found)
                    todo.append(found)
    return sorted(parents | held_by), changes, waits


def _withdrawn(features: dict, change_id: str) -> list[tuple[str, str]]:
    """(parent, what it waits for) for each withdrawn child whose work the squash change_id holds."""
    return [(parent, f"child {child['id']} is withdrawn; squash {child['group']} again without its work")
            for parent, feature in features.items() for child in feature["children"]
            if child["state"] == "withdrawn" and child.get("change_id") == change_id]


def _superseded(features: dict, change_id: str) -> list[tuple[str, str]]:
    """(parent, what it waits for) for each superseded child whose work the squash change_id holds without the work of
    its current attempt."""
    waits = []
    for parent, feature in features.items():
        current = feature.get("current", {})
        changes = {child["id"]: child.get("change_id") for child in feature["children"]}
        waits += [(parent, f"child {name} is superseded; squash again with {current[name]}")
                  for name, held in changes.items()
                  if held == change_id and name in current and changes[current[name]] != change_id]
    return waits
