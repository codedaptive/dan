"""Read the installer's record, ~/.codeteam/install.toml (SPEC v5.5 section 25).

runtime's init and loop's `codeteam2 up` read the record through install_record() to learn
which harnesses the user approved and the develop/candidate/main branch names.
A missing file gives the defaults; a broken one raises ValueError naming the path.
"""
from dan.manifest import reader
from dan.manifest.install_record_write import DEFAULT_PATH
from pathlib import Path


KNOWN_HARNESSES = ("claude_code", "codex")
DEFAULT_BRANCHES = {"develop": "develop", "candidate": "candidate", "main": "main"}


def install_record(path: str | Path | None = None, *, files, team: str | None = None) -> dict:
    """Return the record at `path` (default DEFAULT_PATH) with defaults filled in.

    `hooks_sha256` is `team`'s Codex hooks hash, or None with no team or no entry for it. `codex_path` and
    `codex_version` are the [codex] table's `path` (absolute) and `version`, or None.
    """
    file = Path(files.expanduser(str(path) if path is not None else DEFAULT_PATH))
    if not files.exists(file):
        return _record(file, False, {}, team)
    try:
        data = reader.loads(files.read_text(file))
    except reader.TOMLDecodeError as error:
        raise ValueError(f"{file}: not valid TOML: {error}") from error
    return _record(file, True, data, team)


def _record(file: Path, exists: bool, data: dict, team: str | None) -> dict:
    harness = {name: value for name, value in _table(file, data, "harness").items()
               if name != "codex" or not isinstance(value, dict)}
    branches = _table(file, data, "branches")
    for name, value in harness.items():
        if not isinstance(value, bool):
            raise ValueError(f"{file}: [harness] {name} must be true or false")
    codex = _table(file, data, "codex")
    codex_path = _codex_string(file, codex, "path")
    if codex_path is not None and not Path(codex_path).is_absolute():
        raise ValueError(f"{file}: [codex] path must be absolute")
    return {
        "exists": exists,
        "harness": {name: False for name in KNOWN_HARNESSES} | harness,
        "branches": {
            key: _name(file, branches, "branches", key, default)
            for key, default in DEFAULT_BRANCHES.items()
        },
        "hooks_sha256": None if team is None else _hooks_sha256(file, data, team),
        "codex_path": codex_path,
        "codex_version": _codex_string(file, codex, "version"),
    }


def _codex_string(file: Path, codex: dict, key: str) -> str | None:
    value = codex.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{file}: [codex] {key} must be a string")
    return value


def _hooks_sha256(file: Path, data: dict, team: str) -> str | None:
    value = _table(file, _table(file, data, "codex"), "hooks_sha256").get(team)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{file}: [codex.hooks_sha256] {team} must be a string")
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
