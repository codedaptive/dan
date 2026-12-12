"""_exclusive: hold a file's flock, waiting for it, for codeteam_jj._exclusive."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.contextmanager
def _exclusive(path):
    with open(path, "a") as handle:
        host.fcntl.flock(handle.fileno(), host.fcntl.LOCK_EX)
        with host.codeteam_jj_lock_holder(handle.fileno()):
            yield
