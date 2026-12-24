import re
from pathlib import Path

import dan.landing.checks.off_path as off_path
from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.checks.base_failure_lines import base_failure_lines
from dan.landing.checks.failure_mentions import failure_mentions
from dan.landing.checks.held_failure import held_failure
from dan.landing.folders.ting_index import forget_folder, index_folder
from dan.landing.landing.g7_fix_forward import g7_fix_forward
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
        ports.git_history.prune_worktrees(str(team.repo))
        ports.git_history.add_worktree(str(team.repo), str(tree), base, detached=True)
        try:
            index_folder(ports, tree)
            return ports.jin.tests_for(tree, paths, env=team_env(ports, team, None))
        except JinError as error:
            if "build queue unavailable" in str(error):
                ports.emit(f"G7 base comparison at {base} skipped: build queue unavailable", file=ports.stderr())
                return []
            message = f"Jin cannot run, for creator: G7 base comparison at {base}: {error}"
            team.notify("creator", "NOTE", message)
            die(ports, message, 1)
        finally:
            forget_folder(ports, tree)
            ports.git_history.remove_worktree(str(team.repo), str(tree), force=1)
    finally:
        ports.files.discard_folder(scratch)


def _suspects(rows: list[dict[str, str]], failures: list[str]) -> set[str]:
    reds = [row["test"] for row in rows if row["outcome"] in ("fail", "error")]
    return {failure for failure in failures if any(failure_mentions(test, failure) for test in reds)}


def drop_base_reds(
    ports: LandingPorts, team: LandingTeam, rec: dict, folder: Path, failures: list[str]
) -> tuple[list[str], list[str] | None]:
    if not jin2(team.m):
        return failures, None
    paths = [bare_test_id(failure).partition(":")[0] for failure in failures]
    suspects = _suspects(base_rows(ports, team, rec["base"], paths), failures)
    base_lines = base_failure_lines(ports, team, rec) if suspects else []
    remaining = []
    for failure in failures:
        if failure in suspects and held_failure(base_lines, failure):
            where = re.match(PLACE, failure)
            g7_fix_forward(ports, team, rec, where and where.group(0), failure)
        else:
            remaining.append(failure)
    if not remaining:
        off_path.off_path_no_new_failure(ports, team, rec, folder, "land-verdict", False, [])
    return remaining, base_lines if suspects else None
