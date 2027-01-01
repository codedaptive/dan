from pathlib import Path

from dan.ports.session import WorktreePorts

from .link_tracked_claude import link_tracked_claude
from .provision import Provision


def _shared(provisioner: Provision, claude: Path) -> bool:
    files = provisioner.ports.files
    marker = claude / ".gitignore"
    return files.exists(claude) and (files.is_link(marker) or files.is_dir(marker) or not provisioner.ours(claude))


def recover_zone_claude(ports: WorktreePorts, zone_dir: Path, claude_home: Path, memory_dir: Path) -> bool:
    """Link the team's entries and agent-memory missing from zone_dir/.claude, leaving every occupied or git tracked
    path alone. True when it changed .claude; it does not say the folder is ready."""
    files = ports.files
    claude = zone_dir / ".claude"
    if files.is_link(zone_dir) or not files.is_dir(zone_dir) or files.is_link(claude):
        return False
    if files.exists(claude) and not files.is_dir(claude):
        return False
    provisioner = Provision(ports)
    shared = _shared(provisioner, claude)
    tracked = link_tracked_claude(
        ports, zone_dir, claude_home, provisioner.CLAUDE_ENTRIES, memory_dir, recover=True, shared=shared
    )
    if tracked is not None:
        changed = bool(tracked[0])
    elif shared:
        return False
    else:
        changed = provisioner.link_ignored_claude(
            claude, claude_home, provisioner.CLAUDE_ENTRIES, memory_dir, True, missing_only=True
        )
    if changed:
        files.ensure_folder(memory_dir)
    return changed
