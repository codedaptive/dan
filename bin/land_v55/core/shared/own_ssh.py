# own_ssh: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ssh never prompts and never waits forever: the queue runner runs under launchd, where a push to alphallm sat 6 h
# (moot, 2026-11-08). The same rule as bin/codeteam (83d84d8).
# Every ssh this tool starts goes through codeteam-own, so macOS judges its local-network access as ssh's own and not
# as the runner's (Homebrew's Python under launchd, which has none: "No route to host" to alphaLLM, 2026-11-08 to 11-10).
OWN = str(HERE / "codeteam-own")
_ssh = os.environ.get("GIT_SSH_COMMAND", "")
if "BatchMode=yes" not in _ssh or "timeout" not in _ssh or "codeteam-own" not in _ssh:
    os.environ["GIT_SSH_COMMAND"] = (f"{shlex.quote(OWN)} /usr/bin/timeout 900 ssh -o ConnectTimeout=20 "
                                     "-o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes")
if not os.environ.get("SSH_AUTH_SOCK") or "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
    try:
        _sock = subprocess.run(["launchctl", "getenv", "SSH_AUTH_SOCK"], capture_output=True, text=True,
                               timeout=5).stdout.strip()
        if _sock:
            os.environ["SSH_AUTH_SOCK"] = _sock
    except Exception:
        pass
