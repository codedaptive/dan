"""put_folder_on: a folder's working copy onto a new empty change on a revision, for codeteam_jj.put_folder_on."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def put_folder_on(folder, revision, *, config, run=None) -> None:
    """Put the folder's working copy on a new empty change on top of the revision; takes no lock."""
    if not revision:
        raise ValueError("a revision is required")
    host.require_version(folder, config=config, run=run)
    host._jj(["new", revision], folder, config, run)
