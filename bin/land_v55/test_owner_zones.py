from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def test_owner_zones(team: Team, folder: Path, paths: list[str]) -> list[str] | None:
    """The zones G7 tests for paths by the team's test owner map (S-85, SPEC v5.5 §8 steps 2-3), or None, and the
    caller keeps path reach.

    The zones are the sorted owners (mapped_test_owner on each file stem) of the tests `codegraph affected` names for
    the paths that are not documents (docs_only_suffixes) and of the changed test files among paths (is_test_file with
    test_globs), joined with the team's consumers of each [land.contracts] pattern a path matches, exactly or by
    fnmatch: a contract file adds its consumers' kits (D615). No path that is code or a test: no CodeGraph call, and
    the contract consumers alone. None, so that every doubt runs more: test_owners unset or empty; no `.codegraph`
    index in folder or no CLI; affected fails, outlasts interface_timeout_s or answers in a shape other than an object
    with an "affectedTests" list of strings; or a test with no single owner among the team's zones (none, or "orc")."""
    if not team.c("test_owners", None):
        return None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [path for path in paths if not path.endswith(docs)]
    tests = [path for path in paths if host.is_test_file(path, team.c("test_globs", []))]
    if code:
        if (affected := _affected(team, folder, code)) is None:
            return None
        tests += affected
    owners = {host.mapped_test_owner(team, host.Path(test).stem) for test in tests}
    if "orc" in owners or not owners <= set(team.zones):
        return None
    return sorted(owners | _contract_consumers(team, paths))


def _affected(team: Team, folder: Path, code: list[str]) -> list[str] | None:
    """The test files `codegraph affected` names for code in folder; None without an index or a CLI, or when it fails,
    times out or answers in another shape."""
    if not (folder / ".codegraph").exists() or not host.shutil.which(host.CG):
        return None
    try:
        r = host.subprocess.run([host.CG, "affected", "-p", str(folder), "-j", *code], capture_output=True,
                                text=True, timeout=int(team.c("interface_timeout_s", 180)))
        answer = host.json.loads(r.stdout)
    except (host.subprocess.TimeoutExpired, OSError, ValueError):
        return None
    tests = answer.get("affectedTests") if r.returncode == 0 and isinstance(answer, dict) else None
    if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
        return None
    return tests


def _contract_consumers(team: Team, paths: list[str]) -> set[str]:
    """The team's zones that consume a [land.contracts] pattern one of paths matches, exactly or by fnmatch."""
    return {zone for pattern, consumers in (team.cfg.get("contracts") or {}).items()
            if any(path == pattern or host.fnmatch.fnmatch(path, pattern) for path in paths)
            for zone in consumers if zone in team.zones}
