from __future__ import annotations

import json
import tomllib
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def own_check_ids(ports: LandingPorts, folder: Path, path: str, nested: list[str], level: str) -> list[str]:
    """A folder zone's own checks at level (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): the id of
    each [[check]] whose level is level, in the jin.toml files at or under folder/path ("." is folder itself), taken
    in the order of their folder-relative paths and in file order within each. Directories named in nested
    (folder-relative posix paths: other zones' folders inside this one) and dot-directories (.git, .jin, any name
    starting with a dot) are not walked. A missing folder/path gives []. A file that cannot be read or parsed, whose `check` is not an array of
    tables ([[check]]), or with a check that has no string id raises ValueError naming its folder-relative path, so
    the caller reports a check file it could not read instead of running without it."""
    files = []
    for top, dirs, names in ports.files.walk(folder / path):
        rel = Path(top).relative_to(folder)
        dirs[:] = [d for d in dirs if not d.startswith(".") and (rel / d).as_posix() not in nested]
        if "jin.toml" in names:
            files.append((rel / "jin.toml").as_posix())
    ids = []
    for name in sorted(files):
        try:
            source = ports.files.read_text(folder / name)
        except (OSError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
        checks = check_declarations(source, name)
        ids += [check["id"] for check in checks if check.get("level") == level]
    return ids


def check_declarations(source: str, name: str) -> list[dict]:
    """Read the same validated Jin 1 declarations for level selection and sparse inputs."""
    try:
        checks = tomllib.loads(source).get("check", [])
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
        raise ValueError(f"{name}: check is not an array of tables ([[check]])")
    if not all(isinstance(c.get("id"), str) for c in checks):
        raise ValueError(f"{name}: a [[check]] has no id")
    return checks


def ccjin_has_checks(
    ports: LandingPorts, ccjin: str, level: str, path: str | list[str] | None, folder: Path, env: dict
) -> bool | str:
    """Whether a folder zone has a check at level, from `ccjin status --level <level> <path> --json` run in folder
    (SPEC-tatertot-stage5 §2 G7, G9), for G7 and G9; a list of paths (G7's selectors) passes each of them, and path
    None (G9's integration and validation levels, which name no path) asks `ccjin status --level <level> --json`.
    False only when the answer's checks list is empty and it lists no problem: no check at the level, and ccjin run
    is not called. True when it lists a check or a problem: a problem (a check file with an error) is not "no check", so the gate runs
    `ccjin run` as usual, which exits 2 on it and fails.
    A str, the could-not-start line naming the answer, when the answer is not JSON, has an "error" key or has no checks
    list. Its exit code is not read: it is 6 with checks found and 2 both for no match and for a usage error, so the
    JSON decides."""
    paths = [] if path is None else [path] if isinstance(path, str) else path
    words = ["status", "--level", level, *paths, "--json"]
    status = ports.receipts.capture(folder, words, env=env)
    try:
        answer = json.loads(status.stdout)
    except ValueError:
        answer = None
    if isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list):
        return bool(answer["checks"] or answer.get("problems"))
    return (
        f"ccjin {' '.join(words)} answered (exit {status.returncode}): "
        f"{(status.text().strip() or status.error_text().strip())[:300]}"
    )


def ccjin_answer(ports: LandingPorts, ccjin: str, words: list[str], folder: Path, env: dict) -> list[dict] | None:
    """The checks list of `<ccjin> <words>` run in folder, or None when it does not start or its answer is not a JSON
    object with a checks list, or has an "error" key. Its exit code is not read: ccjin_has_checks says why."""
    try:
        answer = json.loads(ports.receipts.capture(folder, words, env=env).stdout)
    except (OSError, ProcessError, ValueError):
        return None
    if isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list):
        return answer["checks"]
    return None
