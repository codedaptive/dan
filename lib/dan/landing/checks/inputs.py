"""Jin 1 sparse inputs. The checks inventory resolves package covers but can omit the run and extra inputs."""
from __future__ import annotations

import posixpath
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from dan.landing.checks.covers import in_cover
from dan.landing.checks.inventory import check_declarations
from dan.landing.checks.record import git_stdout
from dan.ports.landing import LandingPorts
from dan.zone.checker_identity import shell_tokens


def _paths(check: dict, field: str) -> list[str]:
    value = check.get(field) or []
    if isinstance(value, str):
        value = [] if field == "covers" and value == "package" else [value]
    return [str(PurePosixPath(path)) for path in value if isinstance(path, str) and path]


def _run_paths(check: dict, base: str) -> list[str]:
    """Literal working directories and repository path operands, without evaluating shell code."""
    run = check.get("run") or []
    cwd = check.get("cwd") or check.get("dir")
    if isinstance(run, dict):
        cwd = run.get("cwd") or run.get("dir") or cwd
        run = run.get("argv", [])
    here = posixpath.join(base, cwd or ".")
    paths = [here]
    words = shell_tokens(run) if isinstance(run, str) else list(run)
    for i, word in enumerate(words[:-1]):
        if word.startswith("-") and "c" in word and i and Path(words[i - 1]).name in ("sh", "bash", "zsh"):
            words = shell_tokens(words[i + 1])
            break
    args = iter(words)
    for word in args:
        if word in ("cd", "-C", "--directory", "--cwd"):
            directory = next(args, "")
            if directory == "--":
                directory = next(args, "")
            target = posixpath.join(here, directory)
            paths.append(target)
            if word == "cd":
                here = target
        elif "/" in word:
            paths.append(posixpath.join(here, word.partition("=")[2] if "=" in word else word))
    return [name for path in paths if (name := posixpath.normpath(path)) != "."
            and not name.startswith(("/", "../")) and name != ".."]


def _declarations(ports: LandingPorts, folder: Path, tracked: set[str]) -> dict[str, tuple[str, dict]]:
    """A sparse checkout may itself omit the file declaring a matching check."""
    names = sorted(p for p in tracked if p.endswith("/jin.toml") and not any(
        part.startswith(".") for part in PurePosixPath(p).parts))
    if "jin.toml" in tracked or ports.files.exists(folder / "jin.toml"):
        names.insert(0, "jin.toml")
    declarations = {}
    for name in names:
        if ports.files.exists(folder / name):
            source = ports.files.read_text(folder / name)
        else:
            source = git_stdout(ports, folder, "show", f"HEAD:{name}")
        for row in check_declarations(source, name):
            declarations[row["id"]] = (name, row)
    return declarations


def covering_checks(ports: LandingPorts, folder: Path, paths: list[str], tracked: set[str],
                    *, ids: set[str] | None = None, strict: bool = False) -> Iterator[tuple[str, str, list[str]]]:
    """Select direct matches only. A zone supplies its named ids and sparse roots. A join supplies files."""
    declared = _declarations(ports, folder, tracked)
    ccjin = ports.find_tool("ccjin")[0]
    listed = ports.ccjin_answer(ccjin, ["checks", "--json"], folder, dict(ports.env)) if ccjin else None
    if listed is None and strict:
        raise ValueError(f"cannot read ccjin checks in {folder}")
    if ccjin and listed is None:
        ports.emit(f"ccjin checks --json in {folder} could not be read; using jin.toml", file=ports.stderr())
    rows = list(listed or [])
    if strict and any(not isinstance(row, dict) or not row.get("id") for row in rows):
        raise ValueError(f"invalid ccjin checks in {folder}")
    seen = {row.get("id") for row in rows}
    rows.extend({"id": key} for key in declared if key not in seen)
    for row in rows:
        key = row.get("id", "")
        name, declaration = declared.get(key, ("", {}))
        check = row | declaration
        covers = list(dict.fromkeys([*_paths(row, "covers"), *_paths(declaration, "covers")]))
        extra = [p for source in (declaration, row) for field in ("inputs", "also") for p in _paths(source, field)]
        if covers and "." not in covers and key not in (ids or ()) and not in_cover(
                [*covers, *extra], paths, folders=ids is not None):
            continue
        inputs = [*covers, *extra, *_run_paths(check, posixpath.dirname(name))]
        if name:
            inputs.append(name)
        yield key, check.get("level", ""), list(dict.fromkeys(inputs))
