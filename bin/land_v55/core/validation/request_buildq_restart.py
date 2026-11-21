# request_buildq_restart: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def save_buildq_restart(rdir: Path, request: dict) -> None:
    temporary = rdir / "buildq.tmp"
    temporary.write_text(json.dumps(request) + "\n")
    temporary.replace(rdir / "buildq.json")


def request_buildq_restart(qdir: Path, tip: str, files: list[str]) -> None:
    with restart_lock(qdir) as rdir:
        save_buildq_restart(rdir, {"requested": now(), "requested_ts": time.time(), "tip": tip,
                                  "files": files})
