"""Slot admission's refusal of a team Jin call in a team tree whose manifest turns Jin off."""
from pathlib import Path

from dan.buildq.slot.worktree import build_worktree
from dan.manifest.landing import jin_off_team_tree
from dan.manifest.reader import landing_root
from dan.model.errors import ManifestDepthError

REFUSED = {"prove", "run", "tests-for"}


def _info_form(sub: str, flags: list[str]) -> bool:
    from dan.buildq.slot.client import CCJIN_PROVE_INFO
    info = CCJIN_PROVE_INFO if sub == "prove" else {"--help", "-h"}
    return any(a in info for a in flags)


def jin_off(ports, name: str, args: list[str]) -> str | None:
    """The one `ccdan slot: ` refusal line for a ccjin prove, run or tests-for in a jin = 0 team's tree, else None."""
    from dan.buildq.slot.client import _flags, subcommand
    sub = subcommand(name, args)
    if name != "ccjin" or sub not in REFUSED or _info_form(sub, _flags(args)):
        return None
    path = ports.env.get("CODETEAM_MANIFEST")
    if not path:
        return None
    try:
        manifest = ports.files.realpath(ports.expand(path))
        team = ports.files.read_manifest(manifest, binary=True)
        root = ports.files.realpath(ports.expand(landing_root(team, Path(manifest).stem)))
    except (OSError, ValueError, TypeError, RuntimeError, ManifestDepthError):
        return None
    folder = ports.files.realpath(build_worktree(ports) or str(ports.cwd))
    if not jin_off_team_tree(team, folder, root):
        return None
    return (f"ccdan slot: ccjin {sub} refused: [land] jin = 0 in {path} turns Jin off for this team; "
            "run tests with make zone-test-one")
