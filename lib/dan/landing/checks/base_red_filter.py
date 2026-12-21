import re
from pathlib import Path

import dan.landing.checks.off_path as off_path
import dan.landing.landing.failure as landing_failure
from dan.landing.folders.ting_index import forget_folder, index_folder
from dan.landing.landing.placement import PLACE
from dan.landing.landing.workspace import team_env
from dan.landing.shared.commands import die
from dan.manifest.landing import jin2
from dan.model.errors import JinError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def base_rows(ports: LandingPorts, team: LandingTeam, base: str, paths: list[str]) -> list[dict[str, str]]:
    scratch = Path(ports.files.temporary_folder(prefix="dan-base-reds-"))
    tree = scratch / "tree"
    try:
        ports.git_history.add_worktree(str(team.repo), str(tree), base, detached=True)
        try:
            index_folder(ports, tree)
            return ports.jin.tests_for(tree, paths, env=team_env(ports, team, None))
        except JinError as error:
            message = f"Jin cannot run, for creator: G7 base comparison at {base}: {error}"
            team.notify("creator", "NOTE", message)
            die(ports, message, 1)
        finally:
            forget_folder(ports, tree)
            ports.git_history.remove_worktree(str(team.repo), str(tree), force=1)
    finally:
        ports.files.discard_folder(scratch)


def _matches(row: dict[str, str], path: str, failure: str) -> bool:
    test = row["test"]
    return _names(test, failure) or (path == row["file"] and _names(test.rsplit("::", 1)[-1], failure))


def _names(name: str, failure: str) -> bool:
    return re.search(rf"(?<![\w:]){re.escape(name)}(?![\w])", failure) is not None


def drop_base_reds(
    ports: LandingPorts, team: LandingTeam, rec: dict, folder: Path, failures: list[str]
) -> list[str]:
    if not jin2(team.m):
        return failures
    paths = [failure.partition(":")[0] for failure in failures]
    reds = [row for row in base_rows(ports, team, rec["base"], paths) if row["outcome"] in ("fail", "error")]
    remaining = []
    for path, failure in zip(paths, failures):
        if any(_matches(row, path, failure) for row in reds):
            where = re.match(PLACE, failure)
            landing_failure.g7_fix_forward(ports, team, rec, where and where.group(0), failure)
        else:
            remaining.append(failure)
    if not remaining:
        off_path.off_path_no_new_failure(ports, team, rec, folder, "land-verdict", False, [])
    return remaining
