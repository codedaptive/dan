from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_owner_zones(team: Team, folder: Path, paths: list[str]) -> list[str] | None:
    """The zones G7 tests for paths by the team's test owner map (S-85), or None, and the caller keeps path reach.

    The zones are the sorted owners of the tests `codegraph affected` names for the paths that are not documents
    (docs_only_suffixes) and of the changed test files among paths (is_test_file with test_globs), joined with the
    team's consumers of each [land.contracts] pattern a path matches, exactly or by fnmatch: a contract file adds its
    consumers' kits (D615). A test's owners are mapped_test_owner's zone for its file stem; for a test the map lists
    under two or more zones ("orc"), every one of those zones, since a tie runs every tied zone (Orc #9730). No path
    that is code or a test: no CodeGraph call, and the contract consumers alone. None, so that every doubt runs more:
    test_owners unset or empty; a path is a code-read document (code_read_docs), whose reach g7_commands joins; no
    `.codegraph` index in folder or no CLI; affected fails, outlasts interface_timeout_s or answers in a shape other
    than an object with an "affectedTests" list of strings; or a test no zone of the team's lists."""
    if not team.c("test_owners", None) or host.code_read_docs(team, paths):
        return None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [path for path in paths if not path.endswith(docs)]
    tests = [path for path in paths if host.is_test_file(path, team.c("test_globs", []))]
    if code:
        if (affected := _affected(team, folder, code)) is None:
            return None
        tests += affected
    owners = set().union(*(_owners(team, host.Path(test).stem) for test in tests))
    if not owners <= set(team.zones):
        return None
    return sorted(owners | _contract_consumers(team, paths))


def _owners(team: Team, name: str) -> set[str | None]:
    """The zones the map gives test name: mapped_test_owner's answer, or on a tie ("orc") each zone whose own list
    names it, asked of a view of team with that one zone so mapped_test_owner stays the map's one reader."""
    owner = host.mapped_test_owner(team, name)
    if owner != "orc":
        return {owner}
    return {zone for zone in team.zones if host.mapped_test_owner(_OneZone(team, zone), name) == zone}


class _OneZone:
    """team with zones cut to zone alone; every other attribute, c() included, is team's."""

    def __init__(self, team: Team, zone: str) -> None:
        self._team = team
        self.zones = {zone: team.zones[zone]}

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)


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
