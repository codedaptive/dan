import os

from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.piped_segments import UNKNOWN
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.stdin_file import PIPED
from dan.hooks.zone_guard.strip_keywords import strip_keywords


def _plain(ctx, word, cwd):
    """True when the cat operand `word` names one file the guard can find from `cwd`: not an option, no `$` or
    backtick, no glob or brace character (`*?[{`, which the shell expands to names the guard does not see), and
    absolute or read against a known `cwd`."""
    known = cwd is not None or os.path.isabs(ctx.expand(word))
    return known and not word.startswith("-") and not any(c in word for c in "$`*?[{")


def _ends_line(ctx, path):
    """True when `path` is a regular file the guard can read whose last byte is a newline. A FIFO or a device is
    never opened (os.path.isfile first), so the guard cannot hang on one; an empty file has no last byte."""
    if not ctx.isfile(path):
        return False
    try:
        return ctx.tail(path, 1) == b"\n"
    except OSError:
        return False


def pipe_stdins(ctx, source, segs, starts):
    """The stdins a pipe gives the segment it feeds, `source` being one of piped_segments' sources for it: the index in
    `segs` (segments()) of the segment the pipe reads from, or UNKNOWN. When that segment's command (after
    strip_keywords, split_redirects and strip_prefix) is `cat` with at least one operand and every operand is plain
    (_plain), the absolute path of each operand, read against starts[source], the folder the segment started in;
    else [PIPED], a stdin the guard cannot read. A prefix that moves cat's folder or hands it to a shell (env -C or
    -S, sudo -D, -s or -i) gives [PIPED] too, since its operands are not read from that folder. The reader gets the
    files joined, so a line can run from one file into the next; each path is judged as its own diff, so with two or
    more operands every file but the last must end in a newline (_ends_line), which keeps each line within one file;
    else [PIPED]."""
    if source == UNKNOWN:
        return [PIPED]
    envs, words = strip_prefix(split_redirects(strip_keywords(segs[source]))[0])
    cwd, files = starts[source], words[1:]
    moved = any(k.startswith(" ") for k in envs)
    if moved or not files or os.path.basename(words[0]) != "cat" or not all(_plain(ctx, f, cwd) for f in files):
        return [PIPED]
    paths = [resolve(ctx, f, cwd) for f in files]
    return paths if all(_ends_line(ctx, p) for p in paths[:-1]) else [PIPED]
