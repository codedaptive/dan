"""The OLD_LABEL_PREFIX launchd jobs that run one program, whatever their label suffix (SPEC-launchd-labels 3.2)."""
import plistlib
from pathlib import Path
from xml.parsers.expat import ExpatError

from codeteam_runner_jobs import OLD_LABEL_PREFIX


def old_prefix_labels(program: Path, agents: Path) -> list[tuple[str, Path]]:
    """The Label and plist path of every plist in agents, in name order, whose Label starts with OLD_LABEL_PREFIX and
    a dot and whose ProgramArguments hold program: a team-suffixed old job (com.bob.codeteam-jj-buildq) is found by
    what it runs, and another checkout's old job is left out. The path is the file found, which need not be named
    after its Label. A plist that cannot be read, that plistlib rejects, or that is not a dict, is skipped, as
    share/codeteam_buildq_labels.py skips it."""
    jobs = []
    for path in sorted(agents.glob("*.plist")):
        try:
            with path.open("rb") as f:
                plist = plistlib.load(f)
        except (OSError, plistlib.InvalidFileException, ValueError, ExpatError):
            continue
        if not isinstance(plist, dict) or str(program) not in [str(a) for a in plist.get("ProgramArguments", [])]:
            continue
        if str(plist.get("Label", "")).startswith(f"{OLD_LABEL_PREFIX}."):
            jobs.append((plist["Label"], path))
    return jobs
