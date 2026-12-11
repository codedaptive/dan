"""_record_commit: write a zone's commit record, its squash's change ID and current commit ID, for
codeteam_jj._record_commit."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _record_commit(repo, zone, change_id, commit_id):
    host._write_record(host._zone_file(repo, host.SQUASH_COMMIT_PREFIX, zone), f"{change_id} {commit_id}\n")
