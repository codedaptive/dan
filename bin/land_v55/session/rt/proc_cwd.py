host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def proc_cwd(pid):
    if host.platform.system() == "Linux":
        try:
            return host.os.readlink(f"/proc/{pid}/cwd")
        except OSError:
            return ""
    r = host.subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith("n"):
            return line[1:]
    return ""
