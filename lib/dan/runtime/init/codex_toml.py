from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping


def codex_toml(table: Mapping) -> bytes:
    return "".join(_table((), table)).encode()


def _table(path: tuple[str, ...], table: Mapping) -> Iterator[str]:
    for key, value in table.items():
        if not isinstance(value, dict):
            yield f"{_key(key)} = {_value(value)}\n"
    for key, value in table.items():
        if isinstance(value, dict):
            inner = (*path, key)
            yield f"[{'.'.join(map(_key, inner))}]\n"
            yield from _table(inner, value)


def _key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else _string(key)


def _string(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace("\x7f", "\\u007f")


def _value(value: object) -> str:
    match value:
        case bool():
            return str(value).lower()
        case str():
            return _string(value)
        case int() | float():
            return repr(value)
        case list():
            return f"[{', '.join(map(_value, value))}]"
        case dict():
            return f"{{{', '.join(f'{_key(key)} = {_value(item)}' for key, item in value.items())}}}"
        case _:
            return value.isoformat()
