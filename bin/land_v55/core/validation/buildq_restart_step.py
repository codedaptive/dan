# buildq_restart_step: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def buildq_restart_step(team: Team, qdir: Path | None = None, kickstart: Callable | None = None) -> bool:
    """Restart the build queue at once if a restart is requested: its runner adopts running jobs, so nothing waits
    (D584). One NOTE to the orchestrator says how it went; the request is removed either way."""
    qdir = qdir if qdir is not None else buildq_dir()
    if not (qdir.parent / "restart" / "buildq.json").exists():
        return False
    with restart_lock(qdir) as rdir:
        path = rdir / "buildq.json"
        if not path.exists():
            return False
        request = json.loads(path.read_text())
        try:
            if kickstart is None:
                subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/com.bob.codeteam-buildq"], check=True)
            else:
                kickstart()
        except (OSError, subprocess.CalledProcessError) as ex:
            msg = f"Could not restart com.bob.codeteam-buildq at {request['tip'][:10]}: {ex}; restart it by hand"
        else:
            msg = f"Restarted com.bob.codeteam-buildq for {team.m.get('base', 'main')} {request['tip'][:10]}"
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
        finally:
            path.unlink()
        return True
