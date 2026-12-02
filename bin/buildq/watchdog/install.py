import os
import sys
from pathlib import Path

from buildq.repo_root import BIN, ROOT
from buildq.watchdog.constants import LABEL
from buildq.watchdog.launchd_reinstall import launchd_reinstall
from buildq.watchdog.retire_old_jobs import retire_old_jobs


def install():
    plist = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    log = ROOT / "run" / "watchdog.log"
    program = BIN / "codeteam-watchdog"
    # SPEC-launchd-labels 3.2: the old-prefix job of this label is booted out whatever it runs, and every other
    # old-prefix job whose plist runs this checkout's watchdog, whatever its suffix; another checkout's suffixed job
    # is left alone. While any of them stays loaded the install is refused before any plist is written, so a plist
    # already in place (the running job's) is left as it is.
    loaded = retire_old_jobs(LABEL, program, plist.parent, os.getuid())
    if loaded is not None:
        print(f"{LABEL} not installed: {loaded} is still loaded after its bootout", file=sys.stderr)
        sys.exit(1)
    # A new home has no LaunchAgents folder yet, and a new checkout no run folder; launchd cannot open a log in a
    # folder that does not exist, so the job would never start.
    plist.parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "run").mkdir(parents=True, exist_ok=True)
    plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{LABEL}</string>
<key>ProgramArguments</key><array><string>{program}</string></array>
<key>StartInterval</key><integer>300</integer>
<key>RunAtLoad</key><true/>
<key>ProcessType</key><string>Interactive</string>
<key>StandardOutPath</key><string>{log}</string><key>StandardErrorPath</key><string>{log}</string>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
</dict></plist>
""")
    # Shared's reinstall retires the old-prefix job again (already gone, so it passes), boots out and polls, then
    # bootstraps. SPEC-launchd-labels 3.2: on a reason the new plist goes too, since RunAtLoad would load it at login.
    reason = launchd_reinstall(LABEL, plist, os.getuid())
    if reason is not None:
        plist.unlink(missing_ok=True)
        print(f"{LABEL} not installed: {reason}", file=sys.stderr)
        sys.exit(1)
    print(f"installed {LABEL}")
