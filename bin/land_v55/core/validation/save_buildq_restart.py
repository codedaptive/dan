# save_buildq_restart: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def save_buildq_restart(rdir: Path, request: dict) -> None:
    temporary = rdir / "buildq.tmp"
    temporary.write_text(json.dumps(request) + "\n")
    temporary.replace(rdir / "buildq.json")
