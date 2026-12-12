"""_try_exclusive: take a file's flock if it is free, never waiting, for codeteam_jj._try_exclusive."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.contextmanager
def _try_exclusive(path):
    with open(path, "a") as handle:
        try:
            host.fcntl.flock(handle.fileno(), host.fcntl.LOCK_EX | host.fcntl.LOCK_NB)
            taken = True
        except BlockingIOError:
            taken = False
        if not taken:
            yield False
            return
        with host.codeteam_jj_lock_holder(handle.fileno()):
            yield True
