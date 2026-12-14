# remote_free_gib: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def remote_free_gib(a: dict) -> float | None:
    """Free GiB on the validation machine's volume holding a["path"], or None when it cannot be read.

    The measure is the remote macOS volume's, and dan.buildq.capacity is the one place that knows how to read it
    (NSURL important-usage capacity), so its source is shipped over ssh stdin and run there. A wsl tier has no such
    measure: disk_check skips it before calling here."""
    try:
        # Homebrew's python first, as remote_check's PATH: the product's python, not the Apple 3.9 on ssh's PATH.
        r = ssh(a, f'PATH="/opt/homebrew/bin:/usr/local/bin:$PATH" python3 - {clone_shell_path(a["path"])}', timeout=60,
                input=(HERE.parent / "lib/dan/buildq/capacity.py").read_text()
                + "\nimport sys, subprocess, functools, types\n"
                + "proc = types.SimpleNamespace(run=functools.partial(subprocess.run, capture_output=True, text=True))\n"
                + "print(disk_free_gib(sys.argv[1], proc=proc))\n")
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode:
        return None
    try:  # the driver's print is the last stdout line; the parse takes that line
        return float(r.stdout.split()[-1])
    except (IndexError, ValueError):
        return None
