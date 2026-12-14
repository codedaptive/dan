# plist_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the runner_labels.PREFIX this file uses.
from dan.model import jobs as runner_labels

# ---------------------------------------------------------------- the standing queue and recheck runners (launchd)

def plist_path(team):
    return (Path.home() / "Library" / "LaunchAgents"
            / f"{runner_labels.PREFIX}.codeteam-land.{team.manifest.stem}.plist")
