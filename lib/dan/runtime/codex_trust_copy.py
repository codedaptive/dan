import tomllib
from collections.abc import Mapping
from pathlib import Path

from dan.manifest.reader import loads
from dan.manifest.toml_text import toml_text
from dan.model.errors import FileError
from dan.paths.codex_home import codex_home
from dan.ports.files import Files
from dan.runtime.codex_hooks_record import codex_hooks_record


def _installed_hooks(files: Files, folder: Path) -> bytes:
    try:
        names = files.list_folder(folder)
    except FileError as error:
        raise ValueError(f"{folder}: cannot list plugin versions") from error
    versions = []
    for name in names:
        parts = name.split(".")
        if all(part.isdigit() for part in parts):
            versions.append((tuple(map(int, parts)), name))
    if not versions:
        raise ValueError(f"{folder}: no installed plugin version")
    return files.read_bytes(folder / max(versions)[1] / "hooks" / "hooks.json")


def _approved_tables(profile: Mapping, team: str) -> dict:
    hooks = profile.get("hooks")
    state = hooks.get("state") if isinstance(hooks, dict) else None
    if not isinstance(state, dict):
        raise ValueError("approval profile has no hooks.state table")
    copied = {key: value for key, value in state.items() if key.startswith(f"ccdan@dan-{team}:")}
    if not copied or not all(isinstance(value, dict) for value in copied.values()):
        raise ValueError(f"approval profile has no valid hook approval for ccdan@dan-{team}")
    tables = {"hooks": {"state": copied}}
    if isinstance(profile.get("tui"), dict):
        tables["tui"] = profile["tui"]
    return tables


def _replaced_header(header: dict, tables: dict) -> bool:
    hooks = header.get("hooks")
    if isinstance(hooks, dict):
        return "state" in hooks
    return "tui" in header and "tui" in tables


def _expected_config(path: Path, text: str, tables: dict) -> dict:
    original = tomllib.loads(text)
    hooks = original.get("hooks")
    if isinstance(hooks, dict):
        forbidden = sorted(hooks.keys() - {"state"})
        if forbidden:
            raise ValueError(f"{path}: hooks.{forbidden[0]} is not allowed in config.toml")
    return original | tables


def _replace_tables(path: Path, text: str, tables: dict) -> str:
    expected = _expected_config(path, text, tables)
    kept = []
    lines = text.splitlines(keepends=True)
    start = 0
    keep = True
    for index, line in enumerate(lines):
        if not line.lstrip().startswith("["):
            continue
        try:
            header = tomllib.loads(line)
            tomllib.loads("".join(lines[start:index]))
        except tomllib.TOMLDecodeError:
            continue
        if keep:
            kept.extend(lines[start:index])
        start = index
        keep = not _replaced_header(header, tables)
    if keep:
        kept.extend(lines[start:])
    if kept and not kept[-1].endswith("\n"):
        kept.append("\n")
    result = "".join(kept) + toml_text(tables)
    try:
        actual = tomllib.loads(result)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"{path}: {error}") from error
    if actual != expected:
        raise ValueError(f"{path}: cannot replace approval tables without changing other settings")
    return result


def codex_trust_copy(files: Files, team: str, approval_profile: bytes, *, environ: Mapping[str, str],
                     install_path: str | Path | None = None) -> str:
    home = codex_home(environ, files.expanduser)
    hooks = _installed_hooks(files, home / "plugins" / "cache" / f"dan-{team}" / "ccdan")
    tables = _approved_tables(loads(approval_profile), team)
    path = home / "config.toml"
    files.write_atomic(path, _replace_tables(path, files.read_text(path), tables), preserve_mode=True)
    return codex_hooks_record(files, hooks, install_path)
