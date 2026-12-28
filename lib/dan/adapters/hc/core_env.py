from collections.abc import Mapping

CALLER_KEYS = ("HOME", "USER", "LOGNAME", "LANG", "TMPDIR", "PATH", "CODETEAM_CLAUDE_BIN")
ROUTING_KEYS = ("XDG_RUNTIME_DIR", "XDG_STATE_HOME", "HC_SOCKET")


def core_env(session: str, environ: Mapping[str, str], seat_env: Mapping[str, str]) -> dict[str, str]:
    """The core hands its environment to every seat, so nothing else of the caller's reaches it."""
    return {
        **{key: environ[key] for key in CALLER_KEYS if environ.get(key)},
        **seat_env,
        "HC_SESSION": session,
        **{key: environ[key] for key in ROUTING_KEYS if environ.get(key)},
    }
