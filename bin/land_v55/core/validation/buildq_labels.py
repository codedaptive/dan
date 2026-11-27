# buildq_labels: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
import plistlib
import xml.parsers.expat


def buildq_labels(qdir: Path, agents: Path) -> list[str]:
    """The Label of every launchd plist in agents, in name order, that runs this checkout's bin/codeteam-buildq on
    qdir. Its queue is EnvironmentVariables' CODETEAM_QUEUE_DIR, else the runner's own default, run/queue beside
    bin/ (bin/buildq/runner/main.py), so a runner of the same program on another queue is left alone. A plist that
    cannot be read or parsed, is not a dict, or has no Label, is skipped."""
    program = str(HERE.parent / "bin" / "codeteam-buildq")
    want = qdir.resolve()
    labels = []
    for path in sorted(agents.glob("*.plist")):
        try:
            with path.open("rb") as f:
                plist = plistlib.load(f)
        except (OSError, plistlib.InvalidFileException, ValueError, xml.parsers.expat.ExpatError):
            continue
        if not isinstance(plist, dict) or program not in [str(a) for a in plist.get("ProgramArguments", [])]:
            continue
        queue = plist.get("EnvironmentVariables", {}).get("CODETEAM_QUEUE_DIR") or HERE.parent / "run" / "queue"
        if Path(queue).resolve() == want and plist.get("Label"):
            labels.append(plist["Label"])
    return labels
