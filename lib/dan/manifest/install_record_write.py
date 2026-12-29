import json
import re
from collections.abc import Iterator
from pathlib import Path

from dan.manifest import reader


DEFAULT_PATH = "~/.codeteam/install.toml"


def install_record_write(path: str | Path | None = None, *, files, team: str, hooks_sha256: str,
                         codex_path: str | None = None, codex_version: str | None = None) -> None:
    """Record Codex as approved and `team`'s hooks hash in the record at `path` (default DEFAULT_PATH).

    `codex_path` (absolute) and `codex_version` are written when given. Every other key is kept. A record that
    cannot be parsed or updated, or a relative `codex_path`, raises ValueError naming the path.
    """
    file = Path(files.expanduser(str(path) if path is not None else DEFAULT_PATH))
    if codex_path is not None and not Path(codex_path).is_absolute():
        raise ValueError(f"{file}: [codex] path must be absolute")
    try:
        data = reader.loads(files.read_text(file)) if files.exists(file) else {}
    except reader.TOMLDecodeError as error:
        raise ValueError(f"{file}: not valid TOML: {error}") from error
    _child(file, data, "harness")["codex"] = True
    codex = _child(file, data, "codex")
    codex.update({key: value for key, value in (("path", codex_path), ("version", codex_version))
                  if value is not None})
    _child(file, codex, "hooks_sha256")[team] = hooks_sha256
    files.ensure_folder(file.parent)
    files.write_atomic(file, "".join(_lines((), data)), preserve_mode=True)


def _child(file: Path, table: dict, key: str) -> dict:
    child = table.setdefault(key, {})
    if not isinstance(child, dict):
        raise ValueError(f"{file}: {key} must be a table")
    return child


def _lines(names: tuple[str, ...], table: dict) -> Iterator[str]:
    for key, value in table.items():
        if not isinstance(value, dict):
            yield f"{_key(key)} = {_value(value)}\n"
    for key, value in table.items():
        if isinstance(value, dict):
            yield f"[{'.'.join(map(_key, (*names, key)))}]\n"
            yield from _lines((*names, key), value)


def _key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else _string(key)


def _string(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace("\x7f", "\\u007f")


def _value(value: object) -> str:
    match value:
        case bool():
            return "true" if value else "false"
        case str():
            return _string(value)
        case int() | float():
            return repr(value)
        case list():
            return f"[{', '.join(map(_value, value))}]"
        case dict():
            pairs = ", ".join(f"{_key(key)} = {_value(item)}" for key, item in value.items())
            return f"{{{pairs}}}"
        case _:
            return value.isoformat()
