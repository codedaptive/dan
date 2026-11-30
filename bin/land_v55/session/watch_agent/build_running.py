host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def build_running(cwd):
    """Is a compiler working for this worktree?

    The signal that matters, because a transcript can be silent for twenty
    minutes while swift or cargo grinds. Matching on the worktree path keeps
    a sibling wave's build from counting as this one's.
    """
    if not cwd:
        return False
    try:
        out = host.subprocess.run(["ps", "-axo", "args="], capture_output=True,
                                  text=True, errors="replace").stdout
    except OSError:
        return True          # cannot tell -> assume alive, never false-stall
    base = host.os.path.basename(cwd.rstrip("/"))
    for line in out.splitlines():
        if base and base in line and any(
                t in line for t in ("swift-frontend", "swift-build", "swiftc",
                                    "cargo", "rustc", "make", "xctest",
                                    "swift-test", "xcodebuild")):
            return True
    return False
