"""_record_commit: write a zone's commit record, its squash's change ID and current commit ID, for
codeteam_jj._record_commit."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _record_commit(repo, zone, change_id, commit_id):
    # Written to a temp file in the same folder and renamed over the record, so a reader sees the old line or the new
    # one, never a part of one. The temp name starts with "." so no reader of either record prefix picks it up.
    record = host._zone_file(repo, host.SQUASH_COMMIT_PREFIX, zone)
    handle, temp = host.tempfile.mkstemp(dir=record.parent, prefix=f".{record.name}.")
    with host.os.fdopen(handle, "w") as out:
        out.write(f"{change_id} {commit_id}\n")
    host.os.replace(temp, record)
