from __future__ import annotations

import re
from collections.abc import Mapping

_BARE = re.compile(r"[A-Za-z0-9_-]+")
_ESCAPES = {code: f"\\u{code:04X}" for code in [*range(0x20), 0x7F]} | {
    ord('"'): '\\"', ord("\\"): "\\\\", ord("\n"): "\\n", ord("\t"): "\\t"}


def _string(text: str) -> str:
    return f'"{text.translate(_ESCAPES)}"'


def _key(key: str) -> str:
    return key if _BARE.fullmatch(key) else _string(key)


def _value(path: tuple[str, ...], value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return _string(value)
    raise ValueError(f"toml_text: {'.'.join(path)} holds {type(value).__name__}; only str, bool and tables are written")


def _write(path: tuple[str, ...], table: Mapping, lines: list[str]) -> None:
    for key in table:
        if not isinstance(key, str):
            raise ValueError(f"toml_text: {'.'.join((*path, repr(key)))} has a non-string key")
    scalars = {key: value for key, value in table.items() if not isinstance(value, Mapping)}
    tables = {key: value for key, value in table.items() if isinstance(value, Mapping)}
    if path and (scalars or not tables):
        lines.append(f"[{'.'.join(map(_key, path))}]")
    lines.extend(f"{_key(key)} = {_value((*path, key), value)}" for key, value in scalars.items())
    for key, value in tables.items():
        _write((*path, key), value, lines)


def toml_text(table: Mapping[str, str | bool | Mapping]) -> str:
    lines: list[str] = []
    _write((), table, lines)
    return "".join(f"{line}\n" for line in lines)
