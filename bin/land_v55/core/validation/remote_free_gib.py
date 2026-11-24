# remote_free_gib: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def remote_free_gib(a: dict) -> float | None:
    """Free GiB on the validation machine's volume holding a["path"], or None when it cannot be read.

    The measure belongs to the remote Mac's volume, and share/codeteam_disk_free.py is the one place that knows how to
    read it (NSURL important-usage capacity), so its source is shipped over ssh stdin and run there."""
    try:
        source = (HERE.parent / "share" / "codeteam_disk_free.py").read_text()
        # Homebrew's python first, as remote_check's PATH: the helper needs 3.10+, and ssh's PATH finds Apple's 3.9.
        r = ssh(a, f'PATH="/opt/homebrew/bin:/usr/local/bin:$PATH" python3 - {clone_shell_path(a["path"])}', timeout=60,
                input=source + "\nimport sys\nprint(disk_free_gib(sys.argv[1]))\n")
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode:
        return None
    try:  # the driver's print is the last line, whatever the helper itself prints when run as __main__
        return float(r.stdout.split()[-1])
    except (IndexError, ValueError):
        return None
