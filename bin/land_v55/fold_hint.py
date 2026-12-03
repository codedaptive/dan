from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

_TIP = 'commit_id ++ " " ++ if(conflict, "conflicted", "clean")'


def fold_hint(folder: Path, key: str, oldest: str, cfg: Path) -> str | None:
    """When key's tip is clean (jj marks it not conflicted and its tree holds no .jjconflict-* path, CONFLICT_FILES)
    while oldest, an older commit of key's, is conflicted: the line naming the fold that clears them, `jj squash
    --from '<oldest>::<tip>-' --into <tip>`, with the tip's full commit ID. The fold is the tool's own advice: SPEC
    v5.5 §7 step 1 names the refusal, not the fold. None when the tip is conflicted too, and under history "mr" (no
    jj commits to fold) with no call made."""
    if host.codeteam_jj.history() == "mr":
        return None
    tip, state = host.codeteam_jj._log(folder, key, _TIP, cfg, None).split()
    if state == "conflicted" or host.codeteam_jj.file_list(folder, tip, config=cfg, filesets=host.CONFLICT_FILES):
        return None
    return (f"{key}'s tip {tip} is clean and only older commits are conflicted: fold them into it with "
            f"jj squash --from '{oldest}::{tip}-' --into {tip}")
