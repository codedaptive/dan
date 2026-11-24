import os

from brace_words import brace_words
from zone_guard.check_write import check_write
from zone_guard.expand_target import expand_target
from zone_guard.hard_link import hard_link
from zone_guard.holds_zone import holds_zone
from zone_guard.path_args import path_args
from zone_guard.reaches_allow_file import reaches_allow_file
from zone_guard.resolve import resolve


def _landings(dest, srcs):
    """dest/basename(src) for each source; a source whose braces give too many words to expand (brace_words) lands
    whole, its braces kept, so write_target refuses it."""
    return [os.path.join(dest, s if brace_words(s) is None else os.path.basename(s)) for s in srcs]


def _spread(words):
    """`words` as the shell hands them on: each replaced by the words its braces expand to (brace_words), one with
    too many to expand kept as written."""
    return [w for word in words for w in brace_words(word) or [word]]


def _targets(cmd, pa, cwd):
    """The paths a copy, move or link of the path args pa writes, as check_write is to judge them. Two or more path
    args into an existing folder that holds the zone or reaches the allow list: each landing name dest/basename(src)
    (a source ending in "/" lands as the folder itself; a pattern source lands as a pattern, which write_target
    refuses when it could name the list). A destination holding a backtick or still unknown after expand_target:
    itself and each landing name, so a source named as the list is refused (write_target's `$` and backtick rule).
    ditto merges a folder's contents onto the destination, so it is judged there alone, as is any other
    destination."""
    dest, srcs = pa[-1], pa[:-1]
    if cmd == "ditto" or not srcs:
        return [dest]
    known = expand_target(dest)
    if known is None or "`" in dest:
        return [dest, *_landings(dest, srcs)]
    dp = resolve(known, cwd) if cwd or os.path.isabs(known) else None
    if dp and os.path.isdir(dp) and (holds_zone(dp) or reaches_allow_file(dp)):
        return _landings(dp, srcs)
    return [dest]


def check_copy(cmd, args, cwd):
    """Judges, with check_write, what cp, mv, rsync, install, ln, ditto or link (`cmd`, its raw `args`, run from
    `cwd`) writes: the destination or its landing names (_targets), the path args read as the words their braces
    expand to, as the shell hands them on (`cp {a,b}` copies a onto b). The sources too where the command writes
    them: mv removes them, and a hard link (ln without -s, cp -l: hard_link) is the same file as its source, so a write
    through the link is a write to the source. link SRC DST makes a hard link and takes no options: both are judged."""
    pa = _spread(path_args(args))
    if cmd == "link":
        for a in pa:
            check_write(a, cwd, "link")
        return
    if not pa:
        return
    for target in _targets(cmd, pa, cwd):
        check_write(target, cwd, f"{cmd} into")
    if cmd == "mv" or hard_link(cmd, args):
        for a in pa[:-1]:
            check_write(a, cwd, f"{cmd} from")
