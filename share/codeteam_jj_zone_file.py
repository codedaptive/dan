"""_zone_file: a zone's own file in .jj (its ZIT lock or squash record), for codeteam_jj._zone_file."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _zone_file(repo, prefix, zone, suffix=""):
    # Quoted so a zone name holding "/" stays one file in .jj.
    return host.Path(repo) / ".jj" / f"{prefix}{host.quote(zone, safe='')}{suffix}"
