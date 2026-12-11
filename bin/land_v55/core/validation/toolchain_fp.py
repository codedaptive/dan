# toolchain_fp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def toolchain_fp(a):
    # A wsl tier (tier_host) runs land-check on another machine, so this Mac's toolchain says nothing about it: its
    # settings pin the fingerprint, which land-check compares with its own (check_at refuses a tier without a pin).
    if tier_host(a) is not None:
        return a["toolchain_fp"]
    # The same PATH order land-check uses on alphallm: rustup's toolchain, then Homebrew.
    path = f"{Path.home() / '.cargo' / 'bin'}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    # One stream, stderr into stdout, as land-check hashes `sh -c "$fp_cmd" 2>&1` (problem 8: stdout then stderr
    # never matched a tool that writes to both, such as swift --version).
    r = subprocess.run(["sh", "-c", toolchain_cmd(a)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=dict(os.environ, PATH=path + ":" + os.environ.get("PATH", "")))
    import hashlib
    return hashlib.sha1(r.stdout).hexdigest()[:16]
