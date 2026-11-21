import os
import sys
from pathlib import Path

from buildq.repo_root import BIN, ROOT
from buildq.watchdog.constants import LABEL
from buildq.watchdog.launchd_reinstall import launchd_reinstall


def install():
    plist = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    log = ROOT / "run" / "watchdog.log"
    plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{LABEL}</string>
<key>ProgramArguments</key><array><string>{BIN / 'codeteam-watchdog'}</string></array>
<key>StartInterval</key><integer>300</integer>
<key>RunAtLoad</key><true/>
<key>ProcessType</key><string>Interactive</string>
<key>StandardOutPath</key><string>{log}</string><key>StandardErrorPath</key><string>{log}</string>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
</dict></plist>
""")
    reason = launchd_reinstall(LABEL, plist, os.getuid())
    if reason is not None:
        print(f"{LABEL} not installed: {reason}", file=sys.stderr)
        sys.exit(1)
    print(f"installed {LABEL}")
