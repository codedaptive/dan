# ssh: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
_STDIN_EOF = "CODETEAM_STDIN_EOF"


def ssh(a, cmd, timeout=None, input=None):
    """One command on the validation machine. The time limit is /usr/bin/timeout's, inside codeteam-own, so ssh itself is
    ended at the limit; the caller's own limit, a little longer, is only a backstop. A tier with a shell (tier_host)
    runs `<prefix> bash -l -s` and gets cmd on stdin, with any input carried through _stdin_script."""
    prefix = tier_host(a)
    if prefix is not None:
        cmd, input = f"{prefix} bash -l -s", cmd if input is None else _stdin_script(cmd, input)
    limit = ["/usr/bin/timeout", str(int(timeout))] if timeout else []
    return subprocess.run([OWN, *limit, "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o",
                           "ServerAliveInterval=30", a["host"], cmd], capture_output=True, text=True, input=input,
                          timeout=timeout + 60 if timeout else None)


def _stdin_script(cmd, input):
    """A script that writes input to a temp file through a quoted here-doc, runs cmd with that file as its stdin, and
    exits with cmd's code: the shell reads the script on its own stdin, so cmd cannot read input from there."""
    if _STDIN_EOF in input.splitlines():
        die(f"ssh input holds the here-doc delimiter line {_STDIN_EOF}")
    body = input if not input or input.endswith("\n") else input + "\n"
    return (f"f=$(mktemp) || exit 1\ncat > \"$f\" <<'{_STDIN_EOF}'\n{body}{_STDIN_EOF}\n{{ {cmd}; }} < \"$f\"\n"
            "rc=$?\nrm -f \"$f\"\nexit $rc\n")
