"""Slot admission's refusal of a team Jin call in a team tree whose manifest turns Jin off."""
from pathlib import Path

from dan.buildq.slot.ccjin_info import CCJIN_INFO
from dan.buildq.slot.worktree import build_worktree
from dan.failures.append_unless_logged import append_unless_logged
from dan.manifest.landing import jin_explicitly_off, jin_off_team_tree
from dan.manifest.reader import landing_root
from dan.manifest.team_root import team_root_real
from dan.model.errors import ManifestDepthError
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.paths.program_name import program_name

SLOT = program_name("codeteam-slot")
REFUSED = {"prove", "run", "tests-for"}


def _absolute(ports):
    def expand(named) -> Path:
        root = Path(ports.expand(named))
        if not root.is_absolute():
            raise ValueError(f"team root {named!r} expands to a relative path")
        return root
    return expand


def _root_unknown(ports, path: str, named) -> None:
    ports.report(f"tool fault jin-off-root-unknown: {path} names team root {named!r}, which cannot be expanded; "
                 "the call runs")
    try:
        append_unless_logged(ports.files, ports.clock, fault_log_path(ports.home), tool=program_name("codeteam"),
                             version="unknown", reason=f"jin-off-root-unknown: team root {named!r} in {path}",
                             folder=str(ports.cwd), minutes_lost=0.0)
    except OSError:
        pass


def jin_off(ports, name: str, args: list[str]) -> str | None:
    """The one `ccdan slot: ` refusal line for a ccjin prove, run or tests-for in a jin = 0 team's tree, else None.

    An info form (--help, -h, --version, -V before `--`) is never refused. A team root that cannot be expanded is
    reported on stderr and logged once as a jin-off-root-unknown tool fault, and the call runs."""
    from dan.buildq.slot.client import _flags, subcommand
    sub = subcommand(name, args)
    if name != "ccjin" or sub not in REFUSED or CCJIN_INFO.intersection(_flags(args)):
        return None
    path = ports.env.get(env_name("CODETEAM_MANIFEST"))
    if not path:
        return None
    try:
        manifest = ports.files.realpath(ports.expand(path))
        team = ports.files.read_manifest(manifest, binary=True)
    except (OSError, ValueError, RuntimeError, ManifestDepthError):
        return None
    if not jin_explicitly_off(team):
        return None
    stem = Path(manifest).stem
    root = team_root_real(team, stem, _absolute(ports), ports.files.realpath)
    if root is None:
        return _root_unknown(ports, path, landing_root(team, stem))
    folder = ports.files.realpath(build_worktree(ports) or str(ports.cwd))
    if not jin_off_team_tree(team, folder, root):
        return None
    return (f"{SLOT}: ccjin {sub} refused: [land] jin = 0 in {path} turns Jin off for this team; "
            "run tests with make zone-test-one")
