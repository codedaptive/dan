import os
import tomllib
from pathlib import Path

from dan.manifest.toml_text import toml_text
from dan.ports.files import Files


def _parsed(text: str) -> dict | None:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None


def _team_folder(files: Files, root: Path, path: Path) -> str | None:
    if not path.is_absolute() or not path.is_relative_to(root):
        return None
    relative = Path(os.path.normpath(path.relative_to(root)))
    folder = root / relative
    real_root = files.resolve(root)
    if ".." in relative.parts or not all(files.resolve(each).is_relative_to(real_root) for each in (path, folder)):
        return None
    return str(folder)


def _launch_folders(files: Files, root: Path, cwds: list[Path]) -> list[str]:
    folders = [_team_folder(files, root, cwd) for cwd in cwds]
    outside = [str(cwd) for cwd, folder in zip(cwds, folders) if folder is None]
    if outside:
        raise ValueError(f"Codex seat folders outside the team root {root}: {', '.join(outside)}")
    return list(dict.fromkeys(folders))


def _check_key(path: str) -> None:
    if not os.path.isabs(path) or os.path.normpath(path) != path:
        raise ValueError(f"config.toml: project {path} is not a normalized absolute path")


def _check_project(files: Files, root: Path, path: str, table: object, repo_root: str | None) -> None:
    _check_key(path)
    if path != repo_root and _team_folder(files, root, Path(path)) is None:
        raise ValueError(f"config.toml: project {path} is outside the team root {root}")
    if not isinstance(table, dict):
        raise ValueError(f"config.toml: the project entry for {path} is not a table")
    extra = sorted(set(table) - {"trust_level"})
    if extra:
        raise ValueError(f"config.toml: the project entry for {path} has the unsupported key {extra[0]}")


def _check_projects(files: Files, root: Path, projects: object, targets: list[str], repo_root: str | None) -> None:
    if not isinstance(projects, dict):
        raise ValueError("config.toml: projects is not a table")
    for path, table in projects.items():
        _check_project(files, root, path, table, repo_root)
        if path not in targets and table.get("trust_level") != "trusted":
            raise ValueError(f"config.toml: project {path} is not a seat folder and is not trusted")


def _with_trust(text: str, path: str, table: dict) -> str:
    lines = text.splitlines(keepends=True)
    header = {"projects": {path: {}}}
    at = next((index for index, line in enumerate(lines)
               if line.lstrip().startswith("[") and _parsed(line) == header
               and _parsed("".join(lines[:index])) is not None), None)
    if at is None:
        return text + toml_text({"projects": {path: {"trust_level": "trusted"}}})
    if "trust_level" in table:
        old = next((index for index in range(at + 1, len(lines))
                    if "trust_level" in (_parsed(lines[index]) or {})), None)
        if old is not None:
            del lines[old]
    lines.insert(at + 1, 'trust_level = "trusted"\n')
    return "".join(lines)


def codex_seat_folder_trust(files: Files, root: Path, cwds: list[Path], text: str,
                            repo_root: Path | None = None) -> str:
    """Return the Codex config text with every seat folder under root trusted, or refuse them all.

    repo_root is the manifest repository root, passed only when a seat works in a verified linked worktree of it:
    that exact path is trusted too and may lie outside root. Every other project entry must lie inside root. Every
    entry, existing or added, is keyed by a normalized absolute path, and an existing one holds no key but
    trust_level. An existing entry for any other path must already be trusted.
    """
    paths = _launch_folders(files, root, cwds)
    approved = None if repo_root is None else str(repo_root)
    if approved:
        paths = list(dict.fromkeys([*paths, approved]))
    for path in paths:
        _check_key(path)
    expected = tomllib.loads(text)
    _check_projects(files, root, expected.get("projects", {}), paths, approved)
    result = text if not text or text.endswith("\n") else text + "\n"
    for path in paths:
        table = expected.setdefault("projects", {}).setdefault(path, {})
        if table.get("trust_level") != "trusted":
            result = _with_trust(result, path, table)
            table["trust_level"] = "trusted"
    if tomllib.loads(result) != expected:
        raise ValueError("config.toml: cannot add project trust without changing other settings")
    return result
