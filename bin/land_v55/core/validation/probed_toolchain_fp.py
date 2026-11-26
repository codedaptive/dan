# probed_toolchain_fp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def probed_toolchain_fp(a: dict) -> str | None:
    """The tier's toolchain fingerprint, hashed on the tier from its clone the way the installed land-check does
    (run_land_check cds there, and a rust-toolchain or .python-version file can change the answer), or None when the
    clone is missing, ssh fails or it answers anything but 16 hex characters. The PATH and pipeline must stay in step
    with remote_check.py:17-18 (REMOTE_CHECK's `export PATH=...` and `got=...` lines), or the fingerprint it names
    would never match the one land-check computes."""
    cmd = (f"cd {clone_shell_path(a['path'])} || exit 1\n"
           'export PATH="$HOME/.cargo/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:'
           '/sbin:$PATH"\n'
           f"sh -c {shlex.quote(toolchain_cmd(a))} 2>&1 | shasum | cut -c1-16")
    try:
        r = ssh(a, cmd, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    fp = r.stdout.strip()
    return fp if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{16}", fp) else None
