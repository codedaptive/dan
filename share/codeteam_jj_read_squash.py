"""_read_squash: a squash commit's change ID, commit ID and conflict state, for codeteam_jj._read_squash."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _read_squash(zone_folder, squash_id, config, run):
    line = host._log(zone_folder, squash_id,
                     'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"',
                     config, run)
    fields = line.split()
    if len(fields) != 3 or fields[2] not in ("conflicted", "clean"):
        # jj squash has already moved the zone's changes into squash_id (and, for a new squash, the zone bookmark
        # back to origin, jj-trial-2.log S8), so the error names the commit that now holds them.
        raise host.JjError(f"cannot read the squash from {line!r}; the zone's changes were left in {squash_id}")
    return host.Squash(fields[0], fields[1], fields[2] == "conflicted")
