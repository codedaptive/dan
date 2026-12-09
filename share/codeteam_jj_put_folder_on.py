"""put_folder_on: a zone folder onto its zone's tip, for codeteam_jj.put_folder_on."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def put_folder_on(folder, revision, *, config=None, run=None) -> None:
    """Bring a zone folder to its own zone's tip; takes no lock. ccwuji moves a zone folder only there: a folder on
    branch zone/<z> with revision "zone/<z>" is brought there by `ccwuji folder refresh`; any other revision raises
    JjError naming the folder and the revision, with nothing run beyond reading the folder's branch."""
    if not revision:
        raise ValueError("a revision is required")
    if not revision.startswith("zone/") or (
            host._git(["branch", "--show-current"], folder, config, run).stdout.strip() != revision):
        raise host.JjError(f"put_folder_on: {folder} is not the zone folder of {revision}; ccwuji moves a zone folder "
                           "only to its own zone's tip")
    host.codeteam_ccwuji(["folder", "refresh", str(folder)], folder, config=config, run=run)
