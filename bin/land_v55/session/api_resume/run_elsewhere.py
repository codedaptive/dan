from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def run_elsewhere(t: Team, agents=None, teams=None) -> str | None:
    """The team's manifest of record, when this checkout's teams/<x>.toml is only a copy of a team another checkout's
    tools run: the team's launchd land job (the LABEL_PREFIX one when it reads, else the OLD_LABEL_PREFIX one) names
    that checkout's bin/codeteam-land and a manifest there (the watchdog's runs_from rule). None for a manifest
    outside this checkout's teams/, a team with no land job, or a job that runs this checkout's tool on this manifest.
    Cron's jobs stand aside for such a team (Orc-Codeteam-jj #4273):
    mortar runs codeteam-jj's loop and runners (creator #4155), production's teams/mortar.toml is a stale copy with no
    v55, and its hourly sweep would remove worktrees and branches in mortar's repository by v1 rules; its minute wake
    would start this checkout's loop on that copy if mortar's died."""
    import plistlib
    manifest = host.Path(t.manifest).resolve()
    if manifest.parent != host.Path(teams or host.TOOL_DIR / "teams").resolve():
        return None
    if str(host.TOOL_DIR / "lib") not in host.sys.path:     # once: cron calls this for every team
        host.sys.path.insert(0, str(host.TOOL_DIR / "lib"))
    from dan.model.jobs import PREFIX as LABEL_PREFIX, OLD_PREFIX as OLD_LABEL_PREFIX
    # An unreadable new-prefix job must not hide the old-prefix one (as runner_jobs reads them).
    for prefix in (LABEL_PREFIX, OLD_LABEL_PREFIX):
        try:
            with open(host.Path(agents or host.LAUNCH_AGENTS) / f"{prefix}.codeteam-land.{manifest.stem}.plist",
                      "rb") as f:
                args = [str(a) for a in plistlib.load(f).get("ProgramArguments", [])]
            break
        except Exception:               # no job, or one that does not read as a plist: try the next prefix
            continue
    else:                               # neither reads: this checkout's team
        return None
    land = next((host.Path(a) for a in args if host.Path(a).name == "codeteam-land"), None)
    other = next((host.Path(a) for a in args if a.endswith(".toml")), None)
    if land is None or other is None or land.resolve().parent.parent == host.TOOL_DIR or other.resolve() == manifest:
        return None
    return str(other)
