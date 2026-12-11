"""old_prefix_labels: the launchd plists in a folder whose Label has an old prefix (SPEC-launchd-labels 3.2-3.3)."""

import plistlib
from pathlib import Path
from xml.parsers.expat import ExpatError


def old_prefix_labels(old_prefix: str, agents: Path, program=None) -> list[tuple[str, Path]]:
    """The Label and plist path of every plist in agents, in name order, whose Label starts with old_prefix and a dot,
    and, when program is not None, whose ProgramArguments hold str(program). The path is the file found, which need
    not be named after its Label. A plist that cannot be read, that plistlib rejects, that is not a dict, or that has
    no Label, is skipped."""
    jobs = []
    for path in sorted(agents.glob("*.plist")):
        try:
            with path.open("rb") as f:
                plist = plistlib.load(f)
        except (OSError, plistlib.InvalidFileException, ValueError, ExpatError):
            continue
        if not isinstance(plist, dict) or not str(plist.get("Label", "")).startswith(f"{old_prefix}."):
            continue
        if program is None or str(program) in [str(a) for a in plist.get("ProgramArguments", [])]:
            jobs.append((plist["Label"], path))
    return jobs
