"""The landing, recheck and validation runners a promote of one checkout of codeteam's tools changes (D544).

A runner runs whatever bin/codeteam-land its launchd job names, and its manifest can live in another repo: production's
runners serve codeteam-jj's manifest, and codeteam-jj's fork runs mortar's and temperare's (D413). So the runners to
restart after a promote of a checkout are found from the installed jobs' programs, not from the checkout's teams/
(Orc-Codeteam-jj #4589: mortar's runners kept two-day-old code through about 30 of the fork's promotes).

This module is where codeteam's launchd label prefixes are defined, LABEL_PREFIX and OLD_LABEL_PREFIX, for other code
to import rather than copy. LABELS holds the landing, recheck and validation runner labels under both prefixes, and
runner_jobs reads jobs under both, taking the LABEL_PREFIX one when the same job is installed under each.
OLD_LABEL_PREFIX is exported beside LABEL_PREFIX so that readers and installers can name a job under the old prefix.
"""
import os
from pathlib import Path
import plistlib
from xml.parsers.expat import ExpatError

LABEL_PREFIX = "com.codeteam"
OLD_LABEL_PREFIX = "com.bob"
LABELS = tuple(f"{prefix}.codeteam-{runner}" for prefix in (LABEL_PREFIX, OLD_LABEL_PREFIX)
               for runner in ("land", "recheck", "validate"))


def runner_jobs(repo: Path, agents: Path) -> list[tuple[Path, str]]:
    """(manifest with ~ expanded, subcommand) of each runner job in agents whose program is repo's bin/codeteam-land, in job file
    name order, read under both label prefixes. A job is the four ProgramArguments codeteam-land installs: Python, the
    program, the manifest, the subcommand. A job file that cannot be read is skipped, since launchd cannot run it
    either. When a job's file name after its prefix is kept under both prefixes, only the LABEL_PREFIX one is returned,
    so a promote restarts each runner once; the pick is made after the read and program checks, so another checkout's
    or an unreadable LABEL_PREFIX job never hides this checkout's OLD_LABEL_PREFIX one."""
    program = (Path(repo) / "bin" / "codeteam-land").resolve()
    kept = {}
    for plist in sorted(path for label in LABELS for path in Path(agents).glob(f"{label}.*.plist")):
        try:
            args = plistlib.loads(plist.read_bytes()).get("ProgramArguments", [])
        except (OSError, ValueError, ExpatError):
            continue
        if len(args) == 4 and Path(args[1]).resolve() == program:
            kept[plist.name] = (Path(os.path.expanduser(args[2])), args[3])
    new = f"{LABEL_PREFIX}."
    return [job for name, job in kept.items()
            if name.startswith(new) or new + name.removeprefix(f"{OLD_LABEL_PREFIX}.") not in kept]
