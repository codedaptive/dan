# buildq_dir: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def buildq_dir() -> Path:
    return Path(os.path.expanduser(os.environ.get("CODETEAM_QUEUE_DIR") or HERE.parent / "run" / "queue"))
