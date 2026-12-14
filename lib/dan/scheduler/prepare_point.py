"""The context size at which the zone guard's hook asks a session to hand off (its 70% point)."""
import shlex

# The hook's own defaults (share/claude-hooks/zone_guard: config.PREPARE_AT, mode_context's window).
PREPARE_AT = 0.70
CTX_WINDOW = 200_000


def prepare_point(ports, launch_script) -> float:
    """CT_CTX_PREPARE x CODETEAM_CTX_WINDOW, as the session's hook reads them: each from the `export` lines of the
    launch script it was started with, else this process's environment, else the hook's defaults."""
    env = {}
    try:
        lines = ports.files.read_text(launch_script).splitlines()
    except OSError:
        lines = []
    for line in lines:
        name, _, value = line.removeprefix("export ").partition("=")
        if line.startswith("export ") and name in ("CT_CTX_PREPARE", "CODETEAM_CTX_WINDOW"):
            env[name] = shlex.split(value)[0] if value else ""
    got = {name: env.get(name) or ports.context(name) for name in ("CT_CTX_PREPARE", "CODETEAM_CTX_WINDOW")}
    return float(got["CT_CTX_PREPARE"] or PREPARE_AT) * int(got["CODETEAM_CTX_WINDOW"] or CTX_WINDOW)
