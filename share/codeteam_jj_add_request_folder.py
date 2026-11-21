"""add_request_folder: a request folder cut from its zone's folder, for codeteam_jj.add_request_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_request_folder(repo, zone_folder, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a request folder from the zone's folder at the zone's newest commit, holding only paths."""
    host._add_folder(repo, zone_folder, folder, name, zone, paths, config, run, lock)
