# ssh: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ssh(a, cmd, timeout=None, input=None):
    """One command on the validation machine. The time limit is /usr/bin/timeout's, inside codeteam-own, so ssh itself is
    ended at the limit; the caller's own limit, a little longer, is only a backstop."""
    limit = ["/usr/bin/timeout", str(int(timeout))] if timeout else []
    return subprocess.run([OWN, *limit, "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o",
                           "ServerAliveInterval=30", a["host"], cmd], capture_output=True, text=True, input=input,
                          timeout=timeout + 60 if timeout else None)
