from pathlib import Path

from dan.manifest import reader
from dan.manifest.serialize_toml import serialize_toml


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
    files.write_atomic(file, serialize_toml(data), preserve_mode=True)


def _child(file: Path, table: dict, key: str) -> dict:
    child = table.setdefault(key, {})
    if not isinstance(child, dict):
        raise ValueError(f"{file}: {key} must be a table")
    return child
