"""add_zone_folder: a zone folder at the zone's revision (or on a merge of a list of them), for codeteam_jj.add_zone_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_zone_folder(repo, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a zone folder at the zone's revision, holding only paths.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them.
    """
    host._add_folder(repo, repo, folder, name, zone, paths, config, run, lock)
