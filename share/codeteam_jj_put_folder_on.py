"""put_folder_on: a folder's working copy onto a new empty change on a revision, or under history "ccwuji" a zone folder
onto its zone's tip, for codeteam_jj.put_folder_on."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def put_folder_on(folder, revision, *, config, run=None) -> None:
    """With jj, put the folder's working copy on a new empty change on top of the revision; takes no lock.

    Under history "ccwuji" ccwuji moves a zone folder only to its own zone's tip: a folder on branch zone/<z> with
    revision "zone/<z>" is brought there by `ccwuji folder refresh`; any other revision raises JjError naming the folder
    and the revision, with nothing run beyond reading the folder's branch."""
    if not revision:
        raise ValueError("a revision is required")
    if host.history() == "ccwuji":
        _ccwuji_put(folder, revision, config, run)
        return
    host.require_version(folder, config=config, run=run)
    host._jj(["new", revision], folder, config, run)


def _ccwuji_put(folder, revision, config, run):
    if not revision.startswith("zone/") or (
            host._git(["branch", "--show-current"], folder, config, run).stdout.strip() != revision):
        raise host.JjError(f"put_folder_on: {folder} is not the zone folder of {revision}; ccwuji moves a zone folder "
                           "only to its own zone's tip")
    host.codeteam_ccwuji(["folder", "refresh", str(folder)], folder, config=config, run=run)
