"""fix_folder: Kong's fix folder on a change's current commit, made as a request folder is, for codeteam_jj.fix_folder."""

from pathlib import Path

# git's own trailer reader, the field mr writes on every squash.
_CHANGE_TRAILER = "%(trailers:key=Mortar-Change-Id,valueonly,separator=)"

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_folder(repo, parent, revision, paths, *, config, run=None, lock=None) -> tuple[str, str, Path, str]:
    """Add the folder fix-<change[:12]> under parent, holding only paths, on the current commit of the change revision
    names (current_commit), and return (change, commit, folder, name). current_commit's refusals pass through; a
    folder that exists raises JjError; neither adds anything. A failure after `workspace add` (the sparse set, or the
    read of the folder's @-) leaves the folder and its workspace in place.

    Under history "mr" the folder is an mr request folder of the zone whose squash carries the change (_mr_fix_folder)
    and lock is not used. Removing it is remove_folder's (`mr folder remove` of branch req/<zone>/<name>), and folding
    the fix back is the rework that unchanged_since sees: neither needs code here."""
    change, _ = host.current_commit(repo, revision, config=config, run=run)
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if folder.exists():
        raise host.JjError(f"fix folder {folder} exists")
    if host.history() == "mr":
        return change, _mr_fix_folder(repo, folder, name, change, paths, config, run), folder, name
    # Added by change_id(), never by a commit ID: a commit ID given to workspace add makes a hidden pre-move copy
    # visible again; the change_id() revset names only the visible one.
    host._add_folder(repo, repo, folder, name, f"change_id({change})", paths, config, run, lock)
    return change, host._log(folder, "@-", host._LIST_COMMITS, config, run).strip(), folder, name


def _mr_fix_folder(repo, folder, name, change, paths, config, run) -> str:
    # The zone is the one whose squash at refs/mortar/squash/<zone> carries change as its Mortar-Change-Id; the
    # folder is `mr folder request` on that zone (add_request_folder), so it starts at the zone's tip. Returns the
    # folder's HEAD.
    refs = host._git(["for-each-ref", f"--format=%(refname:lstrip=3) {_CHANGE_TRAILER}", "refs/mortar/squash/"],
                     repo, config, run).stdout
    zones = [zone for zone, _, carried in (line.partition(" ") for line in refs.splitlines())
             if carried.strip() == change]
    if not zones:
        raise host.JjError(f"change {change} is carried by no squash at refs/mortar/squash/")
    host.add_request_folder(repo, None, folder, name, f"zone/{zones[0]}", paths, config=config, run=run)
    return host._git(["rev-parse", "HEAD"], folder, config, run).stdout.strip()
