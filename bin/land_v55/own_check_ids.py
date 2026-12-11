from __future__ import annotations

import os
import tomllib
from pathlib import Path


def own_check_ids(folder: Path, path: str, nested: list[str], level: str) -> list[str]:
    """A folder zone's own checks at level (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): the id of
    each [[check]] whose level is level, in the jin.toml files at or under folder/path ("." is folder itself), taken
    in the order of their folder-relative paths and in file order within each. Directories named in nested
    (folder-relative posix paths: other zones' folders inside this one) and dot-directories (.git, .jin, any name
    starting with a dot) are not walked. A missing folder/path gives []. A file that cannot be read or parsed, whose `check` is not an array of
    tables ([[check]]), or with a check that has no string id raises ValueError naming its folder-relative path, so
    the caller reports a check file it could not read instead of running without it."""
    files = []
    for top, dirs, names in os.walk(folder / path):
        rel = Path(top).relative_to(folder)
        dirs[:] = [d for d in dirs if not d.startswith(".") and (rel / d).as_posix() not in nested]
        if "jin.toml" in names:
            files.append((rel / "jin.toml").as_posix())
    ids = []
    for name in sorted(files):
        try:
            checks = tomllib.loads((folder / name).read_text()).get("check", [])
        except (OSError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
        if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
            raise ValueError(f"{name}: check is not an array of tables ([[check]])")
        if not all(isinstance(c.get("id"), str) for c in checks):
            raise ValueError(f"{name}: a [[check]] has no id")
        ids += [check["id"] for check in checks if check.get("level") == level]
    return ids
