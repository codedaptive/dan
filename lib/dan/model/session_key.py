from collections.abc import Mapping


def session_key(environ: Mapping[str, str]) -> str | None:
    return environ.get("CODETEAM_SESSION") or None
