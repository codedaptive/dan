import tomllib


def _changed(old: dict, new: dict) -> set[str]:
    return {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}


def _unplaced(old: dict, new: dict) -> set[str]:
    names = set()
    for key in _changed(old, new) - {"workspace"}:
        if isinstance(old.get(key), dict) and isinstance(new.get(key), dict):
            names.update(f"{key}.{sub}" for sub in _changed(old[key], new[key]))
        else:
            names.add(key)
    return names


def manifest_changes(old_text: str, new_text: str) -> tuple[set[str], set[str], set[str]] | None:
    try:
        old, new = tomllib.loads(old_text), tomllib.loads(new_text)
    except tomllib.TOMLDecodeError:
        return None
    before, after = old.get("workspace"), new.get("workspace")
    if not isinstance(before, dict) and not isinstance(after, dict):
        return set(), set(), set()
    before = before if isinstance(before, dict) else {}
    after = after if isinstance(after, dict) else {}
    unplaced = _unplaced(old, new)
    unplaced.update(f"workspace.{key}" for key in _changed(before, after) - {"dependencies", "package"})
    deps = _changed(before.get("dependencies", {}), after.get("dependencies", {}))
    fields = _changed(before.get("package", {}), after.get("package", {}))
    return deps, fields, unplaced
