"""add_zone_folder: a zone folder at the zone bookmark, for codeteam_jj.add_zone_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_zone_folder(repo, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a zone folder at the zone bookmark, holding only paths."""
    host._add_folder(repo, repo, folder, name, zone, paths, config, run, lock)
