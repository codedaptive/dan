"""_write_record: replace a zone's record file in the state folder with the given text, atomically, for
codeteam_jj._write_record."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _write_record(record, text):
    # Written to a temp file in the same folder and renamed over the record, so a reader sees the old text or the new
    # text, never a part of one. The temp name starts with "." so no reader of a record prefix picks it up.
    handle, temp = host.tempfile.mkstemp(dir=record.parent, prefix=f".{record.name}.")
    with host.os.fdopen(handle, "w") as out:
        out.write(text)
    host.os.replace(temp, record)
