from types import SimpleNamespace

from dan.model.process import Result


def check_marker(ports: SimpleNamespace, state: str) -> dict:
    if state == "legacy":
        return {"g7_started": "then"}
    seconds, micros = divmod(ports.clock.now_ns() // 1000, 1_000_000)
    ports.proc.programs["combined-tests-run"] = lambda call: (3600 if state == "live" else 0, Result(0, b"", b""))
    pid = ports.proc.spawn_detached(["combined-tests-run"])
    return {"g7_started": "then", "g7_pid": pid, "g7_birth": f"{seconds}.{micros:06d}"}
