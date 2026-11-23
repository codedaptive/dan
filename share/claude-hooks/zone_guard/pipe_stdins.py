import os

from zone_guard.piped_segments import UNKNOWN
from zone_guard.resolve import resolve
from zone_guard.split_redirects import split_redirects
from zone_guard.stdin_file import PIPED
from zone_guard.strip_keywords import strip_keywords
from zone_guard.strip_prefix import strip_prefix


def _plain(word, cwd):
    """True when the cat operand `word` names one file the guard can find from `cwd`: not an option, no `$` or
    backtick, no glob or brace character (`*?[{`, which the shell expands to names the guard does not see), and
    absolute or read against a known `cwd`."""
    known = cwd is not None or os.path.isabs(os.path.expanduser(word))
    return known and not word.startswith("-") and not any(c in word for c in "$`*?[{")


def pipe_stdins(source, segs, starts):
    """The stdins a pipe gives the segment it feeds, `source` being piped_segments' answer for it: the index in
    `segs` (segments()) of the segment the pipe reads from, or UNKNOWN. When that segment's command (after
    strip_keywords, split_redirects and strip_prefix) is `cat` with at least one operand and every operand is plain
    (_plain), the absolute path of each operand, read against starts[source], the folder the segment started in;
    else [PIPED], a stdin the guard cannot read. A prefix that moves cat's folder or hands it to a shell (env -C or
    -S, sudo -D, -s or -i) gives [PIPED] too, since its operands are not read from that folder."""
    if source == UNKNOWN:
        return [PIPED]
    envs, words = strip_prefix(split_redirects(strip_keywords(segs[source]))[0])
    cwd, files = starts[source], words[1:]
    moved = any(k.startswith(" ") for k in envs)
    if moved or not files or os.path.basename(words[0]) != "cat" or not all(_plain(f, cwd) for f in files):
        return [PIPED]
    return [resolve(f, cwd) for f in files]
