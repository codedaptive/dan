import tomllib

from dan.layout.layout_error import LayoutError
from dan.model.layout import Layout


_KINDS = {"sources", "tests", "docs", "scripts", "data", "output"}


def _strings(key: str, value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise LayoutError(f"{key} must be a list of strings")
    return tuple(value)


def _root(index: int, table: object) -> Layout.Root:
    if not isinstance(table, dict):
        raise LayoutError(f"root[{index}] must be a table")
    path = table.get("path")
    if not isinstance(path, str):
        raise LayoutError(f"root[{index}].path must be a string")
    kinds = {}
    for key, value in table.items():
        if key == "path":
            continue
        if key not in _KINDS:
            raise LayoutError(f"unknown key root[{index}].{key}")
        kinds[key] = _strings(f"root[{index}].{key}", value)
    return Layout.Root(path, kinds)


def parse_layout(text: str) -> Layout:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise LayoutError(str(error)) from error
    for key in data:
        if key not in {"top", "root"}:
            raise LayoutError(f"unknown key {key}")
    top = _strings("top", data.get("top"))
    roots = data.get("root", [])
    if not isinstance(roots, list):
        raise LayoutError("root must be an array of tables")
    return Layout(top, tuple(_root(i, table) for i, table in enumerate(roots)))
