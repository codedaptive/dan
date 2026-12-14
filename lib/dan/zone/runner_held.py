"""Whether a runner holds Q/.runner.lock, as it does while it serves Q."""



def runner_held(q, *, ports):
    """Whether a runner holds Q/.runner.lock, as it does while it serves Q: a free lock means none is serving it."""
    try:
        token = ports.files.lock(q / ".runner.lock", timeout=0, create=False)
    except OSError as error:
        if error.errno == 2:
            return False
        raise
    if token is None:
        return True
    ports.files.unlock(token)
    return False
