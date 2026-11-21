# plist_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- the standing queue and recheck runners (launchd)

def plist_path(team):
    return Path.home() / "Library" / "LaunchAgents" / f"com.bob.codeteam-land.{team.manifest.stem}.plist"
