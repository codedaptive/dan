from pathlib import Path

from dan.landing.shared.commands import tool_path
from dan.model import jobs as runner_labels
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def plist_path(ports: LandingPorts, team):
    return (
        Path(ports.files.expanduser("~", strict=True))
        / "Library"
        / "LaunchAgents"
        / f"{runner_labels.PREFIX}.codeteam-land.{team.manifest.stem}.plist"
    )


def service_jobs(ports: LandingPorts, team: Team) -> list[tuple[str, str, Path, Path]]:
    return [
        (
            f"{prefix}.{team.manifest.stem}",
            subcommand,
            plist_path(ports, team).with_name(f"{prefix}.{team.manifest.stem}.plist"),
            team.dir / f"{subcommand}.log",
        )
        for prefix, subcommand in (
            (f"{runner_labels.PREFIX}.codeteam-land", "queue-run"),
            (f"{runner_labels.PREFIX}.codeteam-recheck", "recheck-run"),
            (f"{runner_labels.PREFIX}.codeteam-validate", "validate-run"),
        )
    ]


def service_plist(ports: LandingPorts, team: Team, label: str, subcommand: str, log: Path) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{label}</string>
  <key>ProgramArguments</key><array>
    <string>{ports.python}</string><string>{ports.here / "codeteam-land"}</string>
    <string>{team.manifest}</string><string>{subcommand}</string></array>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>{tool_path(ports, "/usr/bin:/bin:/usr/sbin:/sbin")}</string>
  </dict>
  <key>KeepAlive</key><true/>
  <key>RunAtLoad</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>{log}</string>
  <key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
"""
