# unit_folders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unit_folders(team: Team, tree: Path, zone: str, files: Iterable[str] = ()) -> list[str]:
    """The DIRs whose clean unit records prove zone's units: its test roots that files reach (test_folders). With
    CODETEAM_KINDS_BY_NAME=1, a lane that owns test files in none of its roots (codeteam-jj's tests/unit/land-*.py;
    Orc-Codeteam-jj #4441, D507) proves its units with its root run alone: `zone-test-one DIR=.` runs every owned
    test once (zone-tool test-one), the roots' tests included. Off, the roots: Stage 2 runs tests/unit itself."""
    roots = test_folders(team, tree, zone, "unit", files)
    if kinds_by_name(getattr(team, "m", {}).get("env", {})) and loose_owned_tests(
            Path(tree), team.zones.get(zone, []), test_folders(team, tree, zone, "unit"), unit_plan()):
        return ["."]
    return roots
