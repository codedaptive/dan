from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

_TIP = 'commit_id ++ " " ++ if(conflict, "conflicted", "clean")'


def fold_hint(folder: Path, key: str, oldest: str, cfg: Path) -> str | None:
    """When key's tip is clean (jj marks it not conflicted and its tree holds no .jjconflict-* path, CONFLICT_FILES)
    while oldest, an older commit of key's, is conflicted: the line naming the fold step that clears them,
    `codeteam-land <manifest> fold <zone>`, with the commits it folds (oldest::tip-) and the tip's full commit ID
    (SPEC v5.5 §9 step 3, the message). <manifest> is CODETEAM_MANIFEST, which codeteam-land's main sets for every
    command, else the literal `<manifest>`. None when the tip is conflicted too, and under history "ccwuji" (no jj
    commits to fold) with no call made."""
    if host.codeteam_jj.history() == "ccwuji":
        return None
    tip, state = host.codeteam_jj._log(folder, key, _TIP, cfg, None).split()
    if state == "conflicted" or host.codeteam_jj.file_list(folder, tip, config=cfg, filesets=host.CONFLICT_FILES):
        return None
    return (f"{key}'s tip {tip} is clean and only older commits are conflicted: fold {oldest}::{tip}- into it with "
            f"codeteam-land {host.os.environ.get('CODETEAM_MANIFEST') or '<manifest>'} "
            f"fold {key.removeprefix('zone/')}")
