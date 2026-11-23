"""codeteam_jj_history: which tool writes a team's history, jj or mr, for codeteam_jj.codeteam_jj_history."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def codeteam_jj_history(environ) -> str:
    """Return the CODETEAM_MANIFEST team's `[land] history`, "jj" or "mr"; "jj" when the variable is unset or empty,
    the key is absent or the manifest cannot be read. Any other value, or a `land` that is not a table, raises JjError
    naming it: it is refused, not guessed."""
    path = environ.get("CODETEAM_MANIFEST")
    if not path:
        return "jj"
    try:
        manifest = host.codeteam_jj_manifest(path)
    except host.JjError:
        # A manifest this cannot read must leave a jj team as it is today, so it means jj rather than a refusal.
        return "jj"
    land = manifest.get("land", {})
    if not isinstance(land, dict):
        raise host.JjError(f"[land] = {land!r} in {path}: codeteam needs a table")
    value = land.get("history", "jj")
    if not isinstance(value, str) or value not in host.STATE_FOLDER:
        raise host.JjError(f"[land] history = {value!r} in {path}: codeteam knows only \"jj\" and \"mr\"")
    return value
