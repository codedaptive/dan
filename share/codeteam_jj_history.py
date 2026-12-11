"""codeteam_jj_history: the tool that writes a team's history, which is ccwuji, for codeteam_jj.codeteam_jj_history."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def codeteam_jj_history(environ) -> str:
    """Return the CODETEAM_MANIFEST team's `[land] history`, which can only be "ccwuji"; "ccwuji" too when the variable
    is unset or empty (no team context) or the key is absent. A manifest that cannot be read or parsed raises
    codeteam_jj_manifest's JjError; any other value, or a `land` that is not a table, raises JjError naming it: it is
    refused, not guessed."""
    path = host.codeteam_manifest_path(environ)
    if not path:
        return "ccwuji"
    land = host.codeteam_jj_manifest(path).get("land", {})
    if not isinstance(land, dict):
        raise host.JjError(f"[land] = {land!r} in {path}: codeteam needs a table")
    value = land.get("history", "ccwuji")
    if value != "ccwuji":
        raise host.JjError(f"[land] history = {value!r} in {path}: codeteam knows only \"ccwuji\"")
    return value
