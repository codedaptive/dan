"""write_config: write the team's jj config atomically, for codeteam_jj.write_config."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def write_config(path, *, user_name, user_email, base_bookmark, auto_track=()) -> bool:
    """Write config_text's text to path atomically; return False if the file already held this text."""
    path = host.Path(path)
    text = host.config_text(user_name=user_name, user_email=user_email, base_bookmark=base_bookmark, auto_track=auto_track)
    if path.is_file() and path.read_text() == text:
        return False
    fd, temp = host.tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with host.os.fdopen(fd, "w") as handle:
            handle.write(text)
        host.os.replace(temp, path)
    except BaseException:
        host.os.unlink(temp)
        raise
    return True
