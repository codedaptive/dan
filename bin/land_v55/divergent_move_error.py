from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def divergent_move_error(team: Team, key: str, change: str, base: str, cfg: Path) -> str | None:
    """land's error for a failed move of key ("zone/<z>") whose squash change has more than one visible commit
    (current_commit raises Divergent; never under history "ccwuji"): "change <change> is divergent: current copy <C> (on
    key), other copy <O>; key has moved onto <base>; tell Orc". C is the copy the key bookmark points at (an ancestor
    of key is not current), the others follow in jj's order ("other copies X, Y" for more than one); with no copy at
    key the copies part is "copies <A>, <B>, none on key". The middle clause says "has not moved" when base is not in
    ::key. When a later read fails (JjError) it is "change <change> is divergent: copies <A>, <B>; tell Orc". None
    only when the change is not divergent or current_commit itself fails, so the caller keeps the library's error."""
    jj = host.codeteam_jj
    try:
        jj.current_commit(team.repo, change, config=cfg)
        return None
    except jj.Divergent as divergent:
        copies = divergent.commits
    except jj.JjError:
        return None
    try:
        current = next((copy for copy in copies if _in(team, copy, key, cfg)), None)
        moved = "has moved" if _in(team, base, f"::{key}", cfg) else "has not moved"
    except jj.JjError:
        return f"change {change} is divergent: copies {', '.join(copies)}; tell Orc"
    if current is None:
        places = f"copies {', '.join(copies)}, none on {key}"
    else:
        others = [copy for copy in copies if copy != current]
        places = (f"current copy {current} (on {key}), other {'copy' if len(others) == 1 else 'copies'} "
                  f"{', '.join(others)}")
    return f"change {change} is divergent: {places}; {key} {moved} onto {base}; tell Orc"


def _in(team: Team, revision: str, revset: str, cfg: Path) -> bool:
    """Whether revision is in revset."""
    return bool(host.codeteam_jj._log(team.repo, f"{revision} & {revset}", 'commit_id ++ "\\n"', cfg, None).strip())
