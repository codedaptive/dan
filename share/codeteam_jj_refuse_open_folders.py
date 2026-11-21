"""_refuse_open_folders: raise FoldersOpen while another folder's working copy sits on commits about to be rewritten,
for codeteam_jj._refuse_open_folders."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _refuse_open_folders(zone_folder, rewritten, zone, config, run):
    # A folder whose working copy sits on these commits would be rewritten under its agent, which SPEC v5.5 §9.4
    # forbids (settled S-26). `~ @` leaves out the zone folder's own working copy, which the caller moves itself.
    names = host._log(zone_folder, f"{rewritten} & working_copies() ~ @", host._FOLDER_NAMES, config, run)
    folders = tuple(dict.fromkeys(line.strip() for line in names.splitlines() if line.strip()))
    if folders:
        raise host.FoldersOpen(zone, folders)
