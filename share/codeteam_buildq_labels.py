"""The launchd labels of the build-queue runners that serve one checkout's queue."""

import os
import plistlib
from pathlib import Path
from xml.parsers.expat import ExpatError


def buildq_labels(root: Path, qdir: Path, agents: Path, *, files=None, expand=os.path.expanduser) -> list[str]:
    """The Label of every launchd plist in agents, in name order, that runs root's bin/codeteam-buildq on qdir; root
    is the checkout root. Its queue is EnvironmentVariables' CODETEAM_QUEUE_DIR with ~ expanded, else the runner's
    own default, root's run/queue (lib/dan/buildq/runner/main.py), so a runner of the same program on another queue is
    left alone. A plist that cannot be read, that plistlib rejects (InvalidFileException, ValueError or ExpatError),
    is not a dict, or has no Label, is skipped."""
    program = str(root / "bin" / "codeteam-buildq")
    resolve = files.resolve if files else Path.resolve
    want = resolve(qdir)
    labels = []
    for path in sorted(files.glob(agents, "*.plist") if files else agents.glob("*.plist")):
        try:
            plist = plistlib.loads(files.read_bytes(path) if files else path.read_bytes())
        except (OSError, plistlib.InvalidFileException, ValueError, ExpatError):
            continue
        if not isinstance(plist, dict) or program not in [str(a) for a in plist.get("ProgramArguments", [])]:
            continue
        queue = plist.get("EnvironmentVariables", {}).get("CODETEAM_QUEUE_DIR") or root / "run" / "queue"
        if resolve(Path(expand(queue))) == want and plist.get("Label"):
            labels.append(plist["Label"])
    return labels
