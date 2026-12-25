import os

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.parse_make_args import MAKE_VAR_RE, parse_make_args


def make_root(ctx, words: list[str], cwd: str | None) -> tuple[str | None, list[str]]:
    """(the folder a relative ZONE_ROOT of the command `words` is read from, each value a word of make's command line
    gives ZONE_ROOT). A `!=` value is a command's output, which the guard cannot read: it is refused in a lane
    session and left out of the values in any other. The folder is make's own, its -C
    applied, or None when the guard cannot know it: it holds a `$` or a backtick, or `cwd` is unknown and no -C is
    absolute (the leading `-C .` keeps parse_make_args from reading an unknown `cwd` as the lane's worktree). It is
    `cwd` for any other command and a print-only make."""
    parsed = (parse_make_args(ctx, ["-C", ".", *words[1:]], cwd)
              if os.path.basename(words[0]) in ("make", "gmake") else None)
    if parsed is None:
        return cwd, []
    folder = parsed[0]
    known = folder is not None and "$" not in folder and "`" not in folder
    assigned = [m for m in map(MAKE_VAR_RE.match, words[1:]) if m and m[1] == "ZONE_ROOT"]
    if lane_session(ctx) and any(m[2] == "!" for m in assigned):
        deny(f"`{' '.join(words[:2])}` with ZONE_ROOT!= (a `!=` value is a command whose output the guard cannot read; "
             "write the folder out)")
    return folder if known else None, [m[3] for m in assigned if m[2] != "!"]
