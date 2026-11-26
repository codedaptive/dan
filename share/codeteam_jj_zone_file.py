"""_zone_file: a zone's own file in the state folder (its ZIT lock, squash record, commit record or carried list), for codeteam_jj._zone_file."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _zone_file(repo, prefix, zone, suffix=""):
    # Quoted so a zone name holding "/" stays one file in the state folder.
    return host.Path(repo) / host.STATE_FOLDER[host.history()] / f"{prefix}{host.quote(zone, safe='')}{suffix}"
