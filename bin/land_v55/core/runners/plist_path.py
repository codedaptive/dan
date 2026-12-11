# plist_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_runner_jobs.LABEL_PREFIX this file uses.
import codeteam_runner_jobs

# ---------------------------------------------------------------- the standing queue and recheck runners (launchd)

def plist_path(team):
    return (Path.home() / "Library" / "LaunchAgents"
            / f"{codeteam_runner_jobs.LABEL_PREFIX}.codeteam-land.{team.manifest.stem}.plist")
