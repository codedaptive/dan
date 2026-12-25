from collections.abc import Callable
from pathlib import Path

from dan.landing.land_files import LANDING_FILE
from dan.landing.shared.commands import die
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def remove_detached(ports: LandingPorts, team: Team, rec: dict, tree: Path, clean: Callable[[], None]) -> bool:
    history = ports.git_history
    folder = str(tree)
    try:
        if history.symbolic_ref(folder) is not None:
            return False
    except GitError:
        return False
    head = history.resolve(folder)
    lines = [f"refs/heads/{team.m.get('base', 'main')}"]
    if is_file(team.dir / LANDING_FILE, ports=ports):
        lines.append(f"refs/heads/{team.integration}")
    tips = history.refs(folder, lines)
    if not any(line in tips and history.is_ancestor(folder, head, tips[line]) for line in lines):
        checked = ' or '.join(lines) if len(lines) > 1 else f"{lines[0]}; no landing in flight"
        die(ports, f"{rec['wo']}: {tree} has no branch; HEAD {head} is not on {checked}", 1)
    changed = history.status(folder)
    if changed:
        die(ports, f"{rec['wo']}: {tree} has no branch and uncommitted files: {', '.join(sorted(changed))}", 1)
    clean()
    history.remove_worktree(str(team.repo), folder, force=2)
    return True
