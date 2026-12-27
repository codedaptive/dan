from dan.landing.checks.member_folder import member_folder
from dan.landing.checks.named_members import named_members
from dan.landing.checks.record import git_stdout
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.recorded_tip import recorded_tip
from dan.landing.folders.sets import partner_side
from dan.landing.folders.wuji_partners import wuji_partners
from dan.landing.shared.commands import git
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_pins(ports: LandingPorts, team: Team, members: list[dict]) -> list[str]:
    return sorted(f"{m['zone']}:{m['wo']}@{_commit(ports, team, m['zone'], m['wo'], members)}" for m in members)


def _commit(ports: LandingPorts, team: Team, zone: str, wo: str, members: list[dict]) -> str:
    try:
        joined = member_joined(ports, team, zone, wo)
        if not joined and (tree := member_folder(ports, zone, read_record(ports.files, team.wo_file(wo), None))):
            return git_stdout(ports, tree, "rev-parse", "HEAD")
        if held := _held_commit(ports, team, zone, wo, members):
            return held
        return git_stdout(ports, team.repo, "rev-parse", partner_side(ports, team, f"{zone}/{wo}" if joined else zone))
    except (OSError, ValueError, RuntimeError) as error:
        raise RuntimeError(f"{zone}:{wo} pin cannot be read: {error}") from error


def _held_commit(ports: LandingPorts, team: Team, zone: str, wo: str, members: list[dict]) -> str | None:
    commits = set()
    for member in members:
        if f"{zone}:{wo}" not in named_members(ports, team, member, members):
            continue
        folder = member_folder(ports, member["zone"], read_record(ports.files, team.wo_file(member["wo"]), None))
        if folder is None:
            continue
        tip = recorded_tip(wuji_partners(ports, str(folder)), f"{zone}/{wo}")
        if not tip:
            continue
        result = git(ports, folder, "rev-parse", "--verify", f"{tip}^{{commit}}", check=False)
        if result.returncode:
            continue
        commit = result.stdout.strip()
        if not git(ports, folder, "merge-base", "--is-ancestor", commit, "HEAD", check=False).returncode:
            commits.add(commit)
    return commits.pop() if len(commits) == 1 else None
