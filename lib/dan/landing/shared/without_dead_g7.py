from dan.ports.landing import LandingPorts


def without_dead_g7(ports: LandingPorts, rec: dict) -> dict:
    if "g7_started" not in rec:
        return rec
    pid = rec.get("g7_pid")
    if pid is not None and ports.proc.pid_alive(pid):
        recorded, birth = rec.get("g7_birth"), ports.proc.birth(pid)
        if recorded is None or birth is None or birth == recorded:
            return rec
    return {key: value for key, value in rec.items() if key not in ("g7_started", "g7_pid", "g7_birth")}
