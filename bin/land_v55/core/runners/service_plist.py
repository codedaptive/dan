# service_plist: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def service_plist(team: Team, label: str, subcommand: str, log: Path) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{label}</string>
  <key>ProgramArguments</key><array>
    <string>{sys.executable}</string><string>{Path(__file__).resolve()}</string>
    <string>{team.manifest}</string><string>{subcommand}</string></array>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>{HERE}:{HERE.parent / 'v2' / 'bin'}:{Path.home() / '.cargo' / 'bin'}:/opt/homebrew/bin:{Path.home() / '.local' / 'bin'}:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
  <key>KeepAlive</key><true/>
  <key>RunAtLoad</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>{log}</string>
  <key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
"""
