# buildq_restart_step: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def buildq_restart_step(team: Team, qdir: Path | None = None, kickstart: Callable | None = None,
                        agents: Path | None = None) -> bool:
    """Restart the build queue at once if a restart is requested: its runner adopts running jobs, so nothing waits
    (D584). The runners restarted are the installed launchd agents in agents that run this checkout's build queue on
    qdir (buildq_labels); one on another queue is left running. One NOTE to the orchestrator
    says how it went; the request is removed either way."""
    qdir = qdir if qdir is not None else buildq_dir()
    agents = agents if agents is not None else Path.home() / "Library" / "LaunchAgents"
    if not (qdir.parent / "restart" / "buildq.json").exists():
        return False
    with restart_lock(qdir) as rdir:
        path = rdir / "buildq.json"
        if not path.exists():
            return False
        tip = json.loads(path.read_text())["tip"][:10]
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE", _kickstart_labels(team, qdir, agents, kickstart, tip))
        finally:
            path.unlink()
        return True


def _kickstart_labels(team: Team, qdir: Path, agents: Path, kickstart: Callable | None, tip: str) -> str:
    """Kickstart each build-queue label for qdir and say how it went."""
    labels = buildq_labels(HERE.parent, qdir, agents, files=LocalFiles(), expand=os.path.expanduser)
    if not labels:
        return (f"No installed plist in {agents} runs this checkout's build queue for {qdir}; "
                f"restart it by hand for {tip}")
    for label in labels:
        try:
            if kickstart is None:
                subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/{label}"], check=True)
            else:
                kickstart(label)
        except (OSError, subprocess.CalledProcessError) as ex:
            return f"Could not restart {label} at {tip}: {ex}; restart it by hand"
    return f"Restarted {', '.join(labels)} for {team.m.get('base', 'main')} {tip}"
