from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def paused_replay(folder: Path | str | None) -> dict | None:
    """The zone folder's paused replay as `ccwuji status` answers it ({"commit", "onto", "files"}: the commit whose
    replay onto origin conflicted, the origin it was replayed onto, the files to resolve), or None when the folder is
    not paused, folder is None, or ccwuji refuses (codeteam_ccwuji raises JjError for a missing folder too). wait False:
    a held folders lock is a refusal, not a wait, whether or not the caller holds a ZIT lock."""
    if folder is None:
        return None
    try:
        answer = host.codeteam_jj.codeteam_ccwuji(["status"], folder, actor=None, wait=False)
    except host.codeteam_jj.JjError:
        return None
    return answer.get("paused") if answer.get("outcome") == "paused" else None
