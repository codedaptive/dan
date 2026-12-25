from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.lane_session import lane_session


def unknown_folder(ctx, word):
    """The folder after a cd, pushd, env -C or sudo -D into `word` when the guard cannot tell which one the shell is
    in (several dirs, written so or by braces and patterns, or more than brace_words or glob_matches read): refused
    in a lane session, where every write and R-1 depend on that folder; None, the unknown folder, elsewhere."""
    if lane_session(ctx):
        deny(f"the folder `{word}`: several folders, or more than the guard reads, so it cannot tell which folder the "
             "shell is in and cannot judge the walls or ruling R-1 (no commit or push from the lane's scratchpad) "
             "there; run it from a literal folder (cd <folder> && ..., or git -C <folder>)")
    return None
