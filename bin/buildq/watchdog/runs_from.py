import os
import plistlib
from pathlib import Path

from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX

from buildq.repo_root import ROOT
from buildq.watchdog.constants import LAUNCH_AGENTS


def runs_from(stem, agents=None):
    """(checkout, manifest) when the team's landing runner runs another checkout's tool: its launchd land job names
    that checkout's bin/codeteam-land and the team's manifest there. None when it runs this checkout's tool, or has no
    such job. The job is read from the first of its LABEL_PREFIX and OLD_LABEL_PREFIX plists that reads as a plist, the
    new one first. team-mortar runs codeteam-jj's loop and runners (creator #4155, 2026-11-13: never reinstall them
    from production), so this watchdog starts its dead loop with that checkout's codeteam2 on that manifest, and leaves
    its landing clones alone: their Stage 5 and 6 records are that checkout's (D413)."""
    # An installed job keeps its old label until it is reinstalled (land's installers are another lane's), so both
    # prefixes exist side by side for a time; the new one wins when both read.
    for prefix in (LABEL_PREFIX, OLD_LABEL_PREFIX):
        try:
            with open(Path(agents or LAUNCH_AGENTS) / f"{prefix}.codeteam-land.{stem}.plist", "rb") as f:
                args = [os.path.expanduser(str(a)) for a in plistlib.load(f).get("ProgramArguments", [])]
            break
        except Exception:               # no job, or one that does not read as a plist: try the next prefix
            continue
    else:                               # neither reads: this checkout's, as before
        return None
    land = next((Path(a) for a in args if Path(a).name == "codeteam-land"), None)
    manifest = next((Path(a) for a in args if a.endswith(".toml")), None)
    if land is None or manifest is None or land.resolve().parent.parent == ROOT:
        return None
    return land.parent.parent, manifest
