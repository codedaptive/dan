from dan.manifest import reader
from dan.manifest.install_record_write import DEFAULT_PATH
from pathlib import Path


KNOWN_HARNESSES = ("claude_code", "codex", "agy", "grok")
DEFAULT_BRANCHES = {"develop": "develop", "candidate": "candidate", "main": "main"}


def install_record(path: str | Path | None = None, *, files, team: str | None = None) -> dict:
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
    return {
        "exists": exists,
        "harness": {name: False for name in KNOWN_HARNESSES} | harness,
        "branches": {
            key: _name(file, branches, "branches", key, default)
            for key, default in DEFAULT_BRANCHES.items()
        },
        "hooks_sha256": None if team is None else _hooks_sha256(file, data, team),
        **_program(file, data, "codex"),
        **_program(file, data, "agy"),
        **_program(file, data, "grok"),
        "grok_models": _grok_models(file, data),
    }


def _program(file: Path, data: dict, name: str) -> dict:
    table = _table(file, data, name)
    path = _string(file, table, name, "path")
    if path is not None and not Path(path).is_absolute():
        raise ValueError(f"{file}: [{name}] path must be absolute")
    return {f"{name}_path": path, f"{name}_version": _string(file, table, name, "version")}


def _string(file: Path, table: dict, section: str, key: str) -> str | None:
    value = table.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{file}: [{section}] {key} must be a string")
    return value


def _grok_models(file: Path, data: dict) -> list[str]:
    models = _table(file, data, "grok").get("models", [])
    if not isinstance(models, list) or not all(isinstance(model, str) and model.strip() for model in models):
        raise ValueError(f"{file}: [grok] models must be a list of nonblank strings")
    return models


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
