# stage_alive: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
