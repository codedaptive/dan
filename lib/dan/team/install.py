"""Read the installer's record, ~/.codeteam/install.toml (SPEC v5.5 section 25).

runtime's init and loop's `codeteam2 up` read the record through install_record() to learn
which harnesses the user approved, the develop/candidate/main branch names, and the mirror remote.
A missing file gives the defaults; a broken one raises ValueError naming the path.
"""
import re
from pathlib import Path

from dan.manifest import reader
from dan.paths.default_path import DEFAULT_PATH


KNOWN_HARNESSES = ("claude_code", "codex")
DEFAULT_BRANCHES = {"develop": "develop", "candidate": "candidate", "main": "main"}
_BIN_KEYS = {"path", "version"}


def install_record(path: str | Path | None = None, *, files) -> dict:
    """Return the record at `path` (default DEFAULT_PATH) with defaults filled in."""
    file = Path(files.expanduser(str(path) if path is not None else DEFAULT_PATH))
    if not files.exists(file):
        return _record(file, False, {})
    try:
        data = reader.loads(files.read_text(file))
    except reader.TOMLDecodeError as error:
        raise ValueError(f"{file}: not valid TOML: {error}") from error
    return _record(file, True, data)


def _record(file: Path, exists: bool, data: dict) -> dict:
    harness = _table(file, data, "harness")
    branches = _table(file, data, "branches")
    mirror = _table(file, data, "mirror")
    bins = {name: _bin(file, name, value) for name, value in harness.items() if not isinstance(value, bool)}
    return {
        "exists": exists,
        "harness": {name: False for name in KNOWN_HARNESSES} | harness | dict.fromkeys(bins, True),
        "harness_bin": bins,
        "branches": {
            key: _name(file, branches, "branches", key, default)
            for key, default in DEFAULT_BRANCHES.items()
        },
        "mirror_remote": _name(file, mirror, "mirror", "remote", "origin"),
        "codex_hooks_sha256": _hooks_sha256(file, _table(file, data, "codex")),
    }


def _bin(file: Path, name: str, value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{file}: [harness] {name} must be true, false or a table of path and version")
    if value.keys() != _BIN_KEYS or not all(isinstance(text, str) and text.strip() for text in value.values()):
        raise ValueError(f"{file}: [harness.{name}] must hold exactly path and version, both non-blank strings")
    return value


def _table(file: Path, data: dict, section: str) -> dict:
    table = data.get(section, {})
    if not isinstance(table, dict):
        raise ValueError(f"{file}: [{section}] must be a table")
    return table


def _name(file: Path, table: dict, section: str, key: str, default: str) -> str:
    value = table.get(key, "")
    if not isinstance(value, str):
        raise ValueError(f"{file}: [{section}] {key} must be a string")
    return value if value.strip() else default


def _hooks_sha256(file: Path, codex: dict) -> str | None:
    if "hooks_sha256" not in codex:
        return None
    value = codex["hooks_sha256"]
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{file}: [codex] hooks_sha256 must be 64 lowercase hex characters")
    return value
