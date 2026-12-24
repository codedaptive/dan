import re
from pathlib import Path

from dan.landing.folders.remove_owned_folder import remove_owned_folder
from dan.landing.shared.commands import die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def plain_remove(ports: LandingPorts, team: Team, rec: dict, tree: Path, *, force: bool,
                 checked: bool, tip: str | None) -> str | None:
    request = f"req/{rec['zone']}/{rec['workspace']}"
    try:
        if remove_owned_folder(ports, team.repo, tree, rec["zone"], rec["workspace"]):
            return "ccwuji folder remove answered ok, and the folder was still there after it"
        return f"no git worktree on {request}, so nothing was removed"
    except JjError as error:
        zone = re.escape(rec["zone"])
        refusal = rf"branch (?:refs/heads/)?{re.escape(request)}(?: of .+?)? is not contained in (?:refs/heads/)?zone/{zone}"
        if not re.search(rf"{refusal}(?=\.?$|[\s,;:])", str(error)):
            raise
        if force:
            if not checked:
                raise
            branch = f"refs/heads/zone/{rec['zone']}"
            if tip is None and not ports.git_history.refs(str(tree), (branch,)).get(branch):
                raise
            if "joined" in rec:
                return None
        die(ports, f"{rec['wo']}: its branch is not contained in zone/{rec['zone']}; "
                   "--drop --reason removes it, keeping its tip under refs/wuji/dropped/", 1)
