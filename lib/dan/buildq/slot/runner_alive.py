def runner_alive(ports, q):
    token = ports.files.lock(q / ".runner.lock", timeout=0)
    if token is None:
        return True
    ports.files.unlock(token)
    return False
