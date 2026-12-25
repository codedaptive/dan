import os

from dan.hooks.zone_guard.parse_make_args import MAKE_VAR_RE, parse_make_args


def make_root(ctx, words: list[str], cwd: str | None) -> tuple[str | None, list[str]]:
    """(the folder a relative ZONE_ROOT of the command `words` is read from, each value a word of make's command line
    gives ZONE_ROOT, a `!=` one written as the substitution `$(command)` it is). The folder is make's own, its -C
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
    return folder if known else None, [f"$({m[2]})" if m.string[m.end(1)] == "!" else m[2] for m in assigned]
