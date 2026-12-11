host: object  # set by bin/codeteam-own before this file runs: its globals, read at call time


def main(argv: list[str]) -> int:
    if name := host.refused(argv):
        host.sys.stderr.write(f"codeteam-own: refused {name}: only ssh or /usr/bin/ssh, alone or under "
                              "/usr/bin/timeout <n>, may be started\n")
        return 2
    cmd = host.command(argv)
    try:
        libc = host.ctypes.CDLL(host.ctypes.util.find_library("c"), use_errno=True)
        disclaim = libc.responsibility_spawnattrs_setdisclaim
    except (OSError, AttributeError, TypeError):
        try:
            host.os.execv(cmd[0], cmd)
        except OSError as err:
            host.sys.stderr.write(f"codeteam-own: {cmd[0]}: {err.strerror}\n")
            return 127
    attr = host.ctypes.c_void_p()
    libc.posix_spawnattr_init(host.ctypes.byref(attr))
    disclaim(host.ctypes.byref(attr), 1)
    args = (host.ctypes.c_char_p * (len(cmd) + 1))(*[a.encode() for a in cmd], None)
    env = (host.ctypes.c_char_p * (len(host.os.environ) + 1))(
        *[f"{k}={v}".encode() for k, v in host.os.environ.items()], None)
    pid, early = host.ctypes.c_int(), []

    def forward(n, _frame):
        if not pid.value:
            early.append(n)
            return
        try:
            host.os.kill(pid.value, n)
        except ProcessLookupError:   # the command has already gone; waitpid reports how
            pass

    # The handlers go in before the spawn (Orc-Codeteam-jj #4561): a TERM between posix_spawn and the handlers
    # killed the wrapper and left the command running. Python runs a handler between bytecodes, never inside the
    # posix_spawn call, so one sees either no pid yet (kept in early, sent on below) or the command's pid.
    for s in (host.signal.SIGTERM, host.signal.SIGINT, host.signal.SIGHUP):
        host.signal.signal(s, forward)
    err = libc.posix_spawn(host.ctypes.byref(pid), cmd[0].encode(), None, host.ctypes.byref(attr), args, env)
    if err:
        host.sys.stderr.write(f"codeteam-own: {cmd[0]}: {host.os.strerror(err)}\n")
        return 127
    for n in early:
        forward(n, None)
    return host.exit_status(pid.value)
