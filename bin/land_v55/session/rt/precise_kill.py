host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time

__all__ = ('KILL_WAIT', 'precise_kill')

KILL_WAIT = float(host.os.environ.get("CT_KILL_WAIT", "15"))


def precise_kill(name, e):
    """Kill exactly one process: the PID recorded at launch, after checking its start time, command and cwd
    are still that session's. A failed owner probe sends no signal and records "owner probe failed" in
    e["kill_refused"]."""
    pid = e.get("pid")
    if not host.alive(pid):
        return True
    try:
        owned = host.owner_matches(e)
    except RuntimeError as ex:
        e["kill_refused"] = f"{host.stamp()} owner probe failed: {ex}"
        host.log(f"{name}: kill refused, owner probe failed: {ex}")
        return False
    if not owned:
        e["kill_refused"] = f"{host.stamp()} unknown owner: {pid} (start time differs or none recorded)"
        host.log(f"{name}: kill refused, unknown owner: {pid}")
        return False
    cmd, cwd = host.proc_command(pid), host.proc_cwd(pid)
    want_cwd = host.os.path.realpath(e["cwd"])
    if e.get("match", "claude") not in cmd or host.os.path.realpath(cwd) != want_cwd:
        e["kill_refused"] = f"{host.stamp()} unknown owner: {pid} is now '{cmd[:80]}' in '{cwd}'"
        host.log(f"{name}: kill refused, pid {pid} no longer matches the session")
        return False
    host.log(f"{name}: TERM pid {pid}")
    host.os.kill(pid, host.signal.SIGTERM)
    if host.wait_gone(pid, host.KILL_WAIT):
        return True
    host.log(f"{name}: KILL pid {pid}")
    host.os.kill(pid, host.signal.SIGKILL)
    return host.wait_gone(pid, 5)
