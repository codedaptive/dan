import shlex
from collections.abc import Callable, Iterable
from pathlib import Path

from dan.landing.checks.proof import proven
from dan.landing.comment_only.entries import units_pass
from dan.manifest.reader import runs_ccjin
from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.landing.workspace import team_env
from dan.landing.shared.commands import out
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.testsel.kinds import kinds_by_name
from dan.zone.plan import plan_tests
from dan.zone.storage import is_file


def lane_test_key(zone: str, group: str) -> str:
    """The record key of a lane's own test command. A group other than unit adds zone.mk's ` test-group=<group>`
    word (ZONE_TEST_GROUP_KEY), so an integration run is a group record that never counts as unit evidence."""
    return f"lane {zone}" + (f" test-group={group}" if group != "unit" else "")


def lane_owns_join(team, zone: str, *, ports: LandingPorts) -> str:
    """The lane's owns as the manifest gives them now, joined by ":" as a session's CODETEAM_OWNS is (bin/codeteam's
    launch script). unit_step_keys asks make for the key with it and the refusal's commands carry it, so both name the
    same owns."""
    return ":".join(lane_rec(team, zone).get("owns", []))


def unit_plan(group: str='unit', *, ports: LandingPorts) -> Callable[[Path, str], list]:
    """zone-tool's runs for an owned file in a run of group (unit, or G4's integration) with the switch on (D507):
    empty when the file is no test the plan can place in that group (a script or shell test of another group, or a
    file the plan does not run). An unnamed pytest file is listed for every group: the kinds plugin decides its group
    at collection (dan.program.kinds)."""
    return lambda path, rel: plan_tests(path, rel, True, group, True, ports=ports.zone_ports())[0]


def unit_folders(team, tree: Path, zone: str, files: Iterable[str]=(), *, ports: LandingPorts) -> list[str]:
    """The DIRs whose clean unit records prove zone's units: its test roots that files reach (test_folders). With
    CODETEAM_KINDS_BY_NAME=1, a lane that owns test files in none of its roots (codeteam-jj's tests/unit/land-*.py;
    Orc-Codeteam-jj #4441, D507) proves its units with its root run alone: `zone-test-one DIR=.` runs every owned
    test once (zone-tool test-one), the roots' tests included. Off, the roots: Stage 2 runs tests/unit itself."""
    roots = test_folders(ports, team, tree, zone, "unit", files)
    if kinds_by_name(getattr(team, "m", {}).get("env", {})) and ports.loose_owned_tests(
            Path(tree), team.zones.get(zone, []), test_folders(ports, team, tree, zone, "unit"), unit_plan(ports=ports)):
        return ["."]
    return roots


def unit_step_keys(team, tree: Path, zone: str, files: Iterable[str]=(), *, ports: LandingPorts) -> list[str] | None:
    if jin2(team.m):
        return None
    if runs_ccjin(team):
        try:
            return ports.zone_check_ids(team, tree, zone, "unit") or None
        except ValueError:
            return None
    if lane_rec(team, zone).get("test"):
        return [lane_test_key(zone, "unit")]
    keys = []
    env = team_env(ports, team, "unit")
    if kinds_by_name(getattr(team, "m", {}).get("env", {})):
        env["CODETEAM_OWNS"] = lane_owns_join(team, zone, ports=ports)
    for folder in unit_folders(team, tree, zone, files, ports=ports):
        result = ports.proc.run(
            ["make", "--no-print-directory", "-s",
             *next((["-f", name] for name in ("GNUmakefile", "makefile", "Makefile") if is_file(tree / name, ports=ports)), []),
             "-f", "-", f"DIR={folder}", "codeteam-unit-key"], cwd=str(tree),
            stdin=b"codeteam-unit-key:\n\t@$(info CODETEAM-UNIT-KEY=$(strip $(ZONE_TEST_ONE_KEY))):\n",
            env=env)
        key = next((line.removeprefix("CODETEAM-UNIT-KEY=") for line in result.text().splitlines()
                    if line.startswith("CODETEAM-UNIT-KEY=")), "")
        if result.returncode or not key:
            return None
        keys.append(key)
    return keys


def root_run_step(team, zone: str, cls: str, *, ports: LandingPorts) -> tuple[str, str]:
    """A lane's root run at class cls: `zone-test-one DIR=.` from the team's test template, which runs every
    owned test once in the run's group (zone-tool test-one). Stage 2's unit records (unit_record_steps) and G4's
    integration steps (zone_zit_steps) both take it. It carries CODETEAM_KINDS_BY_NAME=1 and CODETEAM_OWNS, as every
    kinds-on step does (unit_record_steps says why)."""
    from dan.landing.landing.checks import TEST_TEMPLATE

    owns = shlex.quote(lane_owns_join(team, zone, ports=ports))
    return (f"tests {zone} (.)", f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} "
            + team.c("test", TEST_TEMPLATE).replace("{dir}", ".").replace("{zone}", shlex.quote(zone))
            .replace("{cls}", cls))


def unit_record_steps(team, tree: Path, zone: str, files: Iterable[str], cls: str, *, ports: LandingPorts) -> list[tuple[str, str]]:
    """The steps that make the records unit_step_keys looks for (D495): the root run (root_run_step) when that is the
    evidence (D507), else the zone's unit steps, at class cls. The switch-on refusal prints their commands at class dev,
    one per line; a set member with no record at its own tip runs them on the set's merged tips at class land (D547).
    Each carries CODETEAM_KINDS_BY_NAME=1: a session started before the switch lacks it and would make a record under
    another key (Orc-Moot #4475, D514); a queued job takes the submitter's environment. They carry CODETEAM_OWNS too: a
    session keeps the owns it was launched with, and after a manifest owns change its record would name the old ones
    (Orc-Codeteam-jj #4499, D519). On a team that runs ccjin, zone_tests' ccjin step alone, or none when the lane
    names no unit check."""
    if jin2(team.m):
        return []
    from dan.landing.landing.checks import zone_tests

    files = list(files)
    if runs_ccjin(team):
        return zone_tests(ports, team, tree, zone, cls, files=files)
    if not lane_rec(team, zone).get("test") and unit_folders(team, tree, zone, files, ports=ports) == ["."]:
        return [root_run_step(team, zone, cls, ports=ports)]
    owns = shlex.quote(lane_owns_join(team, zone, ports=ports))
    return [(name, f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} {cmd}")
            for name, cmd in zone_tests(ports, team, tree, zone, cls, files=files)]


def commit_record(tree: str | Path, commit: str, key: str, *, ports: LandingPorts) -> int:
    """Ask zone-tool for the newest clean unit evidence at this exact commit and key."""
    return ports.proc.run([str(ports.zone_tool_path), "commit-record", commit, "--key", key],
                          cwd=str(tree), stdin=None).returncode


def current_units(team, tree: Path, zone: str, files: Iterable[str]=(), *, ports: LandingPorts) -> bool:
    if jin2(team.m):
        return proven(ports, team, tree, "HEAD")["exit"] == 0
    if runs_ccjin(team):
        return ports.ccjin_units_proven(team, tree, zone)
    keys = unit_step_keys(team, tree, zone, files, ports=ports)
    if keys is None:
        return False
    commit = out(ports, tree, "rev-parse", "HEAD")
    return units_pass(commit_record(tree, commit, key, ports=ports) for key in keys)
