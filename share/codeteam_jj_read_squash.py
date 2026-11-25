"""_read_squash: a squash commit's change ID, commit ID and conflict state, for codeteam_jj._read_squash."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _read_squash(zone_folder, squash_id, config, run):
    line = host._log(zone_folder, squash_id,
                     'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"',
                     config, run)
    fields = line.split()
    if len(fields) != 3 or fields[2] not in ("conflicted", "clean"):
        # squash_id already holds the zone's changes. For a new squash they are folded copies: the zone bookmark and
        # the zone's own commits are untouched. For a rework they are the zone's own commits, folded in, and the zone
        # bookmark is already on squash_id.
        raise host.JjError(f"cannot read the squash from {line!r}; the zone's changes were left in {squash_id}")
    return host.Squash(fields[0], fields[1], fields[2] == "conflicted")
