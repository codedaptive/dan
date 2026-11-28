"""The landing, recheck and validation runners a promote of one checkout of codeteam's tools changes (D544).

A runner runs whatever bin/codeteam-land its launchd job names, and its manifest can live in another repo: production's
runners serve codeteam-jj's manifest, and codeteam-jj's fork runs mortar's and temperare's (D413). So the runners to
restart after a promote of a checkout are found from the installed jobs' programs, not from the checkout's teams/
(Orc-Codeteam-jj #4589: mortar's runners kept two-day-old code through about 30 of the fork's promotes).

This module is where codeteam's launchd label prefixes are defined, LABEL_PREFIX and OLD_LABEL_PREFIX, for other code
to import rather than copy. LABELS, the runner job labels runner_jobs reads, are built from OLD_LABEL_PREFIX, the prefix
the installed runner jobs carry. OLD_LABEL_PREFIX is exported beside LABEL_PREFIX so that code installing a job under
the new prefix can name the job under the old one and boot it out.
"""
from pathlib import Path
import plistlib
from xml.parsers.expat import ExpatError

LABEL_PREFIX = "com.codeteam"
OLD_LABEL_PREFIX = "com.bob"
LABELS = tuple(f"{OLD_LABEL_PREFIX}.codeteam-{runner}" for runner in ("land", "recheck", "validate"))


def runner_jobs(repo: Path, agents: Path) -> list[tuple[Path, str]]:
    """(manifest, subcommand) of each runner job in agents whose program is repo's bin/codeteam-land, in job file
    name order. A job is the four ProgramArguments codeteam-land installs: Python, the program, the manifest, the
    subcommand. A job file that cannot be read is skipped, since launchd cannot run it either."""
    program = (Path(repo) / "bin" / "codeteam-land").resolve()
    jobs = []
    for plist in sorted(path for label in LABELS for path in Path(agents).glob(f"{label}.*.plist")):
        try:
            args = plistlib.loads(plist.read_bytes()).get("ProgramArguments", [])
        except (OSError, ValueError, ExpatError):
            continue
        if len(args) == 4 and Path(args[1]).resolve() == program:
            jobs.append((Path(args[2]), args[3]))
    return jobs
