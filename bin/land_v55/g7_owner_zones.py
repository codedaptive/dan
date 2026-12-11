from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_owner_zones(team: Team, folder: Path, paths: list[str]) -> list[str] | None:
    """The zones G7 tests for paths by the team's test owner map (S-85), or None, and the caller keeps path reach.

    The zones are the sorted owners of the tests `codegraph affected` names for the paths that are not documents
    (docs_only_suffixes) and of the changed test files among paths (is_test_file with test_globs), joined with
    contract_consumers' zones, the team's consumers of each [land.contracts] pattern a path matches: a contract file
    adds its consumers' kits (D615). A test's owners are path_test_owner's zone for its path; for a test the map lists
    under two or more zones ("orc"), every one of those zones, since a tie runs every tied zone (Orc #9730). No path
    that is code or a test: no CodeGraph call, and the contract consumers alone. None, so that every doubt runs more:
    test_owners unset or empty; a path is a code-read document (code_read_docs), whose reach g7_commands joins;
    the root index_root picks has no CodeGraph database (.codegraph/codegraph.db), or no CLI (each printing one line that says so); reading team.repo's
    index, a code path team.repo lacks; affected fails or answers in a shape other than an object with an
    "affectedTests" list of strings; or a test no zone of the team's lists."""
    if not team.c("test_owners", None) or host.code_read_docs(team, paths):
        return None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [path for path in paths if not path.endswith(docs)]
    tests = [path for path in paths if host.is_test_file(path, team.c("test_globs", []))]
    if code:
        if (affected := _affected(team, folder, code)) is None:
            return None
        tests += affected
    owners = set().union(*(_owners(team, test) for test in tests))
    if not owners <= set(team.zones):
        return None
    return sorted(owners | host.contract_consumers(team, paths))


def _owners(team: Team, test: str) -> set[str | None]:
    """The zones the map gives the test at path test: path_test_owner's answer, or on a tie ("orc") each zone whose
    own list names it, asked of a view of team with that one zone so mapped_test_owner stays the map's one reader."""
    owner = host.path_test_owner(team, test)
    if owner != "orc":
        return {owner}
    return {zone for zone in team.zones if host.path_test_owner(_OneZone(team, zone), test) == zone}


class _OneZone:
    """team with zones cut to zone alone; every other attribute, c() included, is team's."""

    def __init__(self, team: Team, zone: str) -> None:
        self._team = team
        self.zones = {zone: team.zones[zone]}

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)


def _affected(team: Team, folder: Path, code: list[str]) -> list[str] | None:
    """The test files `codegraph affected` names for code, read from index_root's index (folder's, else team.repo's);
    None without a CodeGraph database (.codegraph/codegraph.db) there or a CLI, each printing one line that says so
    and that path reach decides, when it fails or answers in another shape, or when team.repo's index is read and a
    code path is missing from team.repo, since that index cannot name the tests of a file it lacks."""
    root = host.index_root(team, folder)
    if not (root / ".codegraph" / "codegraph.db").exists():
        print(f"G7 test owners: no CodeGraph index in {root}, zones by path reach")
        return None
    if not host.shutil.which(host.CG):
        print("G7 test owners: codegraph not installed, zones by path reach")
        return None
    if root != folder and not all((root / path).exists() for path in code):
        return None
    try:
        r = host.subprocess.run([host.CG, "affected", "-p", str(root), "-j", *code], capture_output=True,
                                text=True)
        answer = host.json.loads(r.stdout)
    except (OSError, ValueError):
        return None
    tests = answer.get("affectedTests") if r.returncode == 0 and isinstance(answer, dict) else None
    if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
        return None
    return tests
