import os

from brace_words import brace_words
from zone_guard.check_write import check_write
from zone_guard.expand_target import expand_target
from glob_matches import glob_matches
from zone_guard.hard_link import hard_link
from zone_guard.holds_zone import holds_zone
from zone_guard.literal_paths import literal_paths
from zone_guard.path_args import path_args
from zone_guard.reaches_allow_file import reaches_allow_file
from zone_guard.resolve import resolve


def _landings(dest, srcs):
    """dest/basename(src) for each source; a source whose braces give too many words to expand (brace_words) lands
    whole, its braces kept, so write_target refuses it."""
    return [os.path.join(dest, s if brace_words(s) is None else os.path.basename(s)) for s in srcs]


def _spread(words, cwd):
    """`words` as the shell hands them on: each replaced by the words its braces expand to (brace_words), one with too
    many to expand kept as written; and each of those but the destination's by the files its pattern matches
    (glob_matches, after expand_target), a word unknown, matching nothing or past either of glob_matches' caps kept
    as written, so write_target refuses it wherever check_write judges it as a write. The destination stays a
    pattern, so check_write judges it at every file it matches, whichever of them the shell makes the destination."""
    spread = []
    for i, word in enumerate(words):
        for w in brace_words(word) or [word]:
            known = expand_target(w)
            matches = None if i == len(words) - 1 or known is None else glob_matches(known, cwd)
            spread += matches if isinstance(matches, list) and matches else [w]
    return spread


def _targets(cmd, pa, cwd):
    """The paths a copy, move or link of the path args pa writes, as check_write is to judge them. Two or more path
    args into an existing folder that holds the zone or reaches the allow list: each landing name dest/basename(src)
    (a source ending in "/" lands as the folder itself; a pattern source that matched nothing lands as a pattern,
    which write_target refuses). A destination write_target cannot read (a backtick, a `$` still unknown after
    expand_target) is judged alone, and refused there. ditto merges a folder's contents onto the destination, so it
    is judged there alone, as is any other destination, a one-path ln's ./basename(SRC) (_one_path_ln) among them."""
    dest, srcs = pa[-1], pa[:-1]
    known = expand_target(dest)
    if cmd == "ditto" or not srcs or known is None or "`" in dest:
        return [dest]
    dp = resolve(known, cwd) if cwd or os.path.isabs(known) else None
    if dp and os.path.isdir(dp) and (holds_zone(dp) or reaches_allow_file(dp)):
        return _landings(dp, srcs)
    return [dest]


def _one_path_ln(words, pa):
    """(words, pa) with the destination a one-path ln (`ln SRC`, `ln -s SRC`) creates added: ./basename(SRC), in the
    folder it runs from (a source ending in "/" names the folder itself)."""
    dest = os.path.basename(pa[0].rstrip("/")) or pa[0]
    return words + [dest], pa + [dest]


def _literal_sources(words, cwd, how, destructive=False):
    """Judges, with check_write, each word of `words` with expanding braces read with its braces kept
    (literal_paths), as a written source: the guard cannot tell a quoted `'{a,b}'` from an unquoted one."""
    for word in words:
        for p in literal_paths(word, cwd):
            check_write(p, cwd, how, literal=True, destructive=destructive)


def check_copy(cmd, args, cwd):
    """Judges, with check_write, what cp, mv, rsync, install, ln, ditto or link (`cmd`, its raw `args`, run from
    `cwd`) writes: the destination or its landing names (_targets), the path args read as the shell hands them on
    (_spread: `cp {a,b}` copies a onto b, `cp *.txt d` each matching file); ln of one path writes ./basename(SRC)
    (_one_path_ln). The sources too where the command writes
    them: mv removes them, and a hard link (ln without -s, cp -l: hard_link) is the same file as its source, so a write
    through the link is a write to the source. link SRC DST makes a hard link and takes no options: both are judged.
    A word with expanding braces is also judged read with its braces kept (literal_paths), since its quotes are gone:
    the destination's as a destination, against the spread sources (a superset of the quoted reading's), and for a
    command that writes its sources, each source's as a source."""
    words = path_args(args)
    pa = _spread(words, cwd)
    if cmd == "link":
        for a in pa:
            check_write(a, cwd, "link")
        _literal_sources(words, cwd, "link")
        return
    if not pa:
        return
    if cmd == "ln" and len(pa) == 1:
        words, pa = _one_path_ln(words, pa)
    for target in _targets(cmd, pa, cwd):
        check_write(target, cwd, f"{cmd} into")
    for dest in literal_paths(words[-1], cwd):
        for target in _targets(cmd, pa[:-1] + [dest], cwd):
            check_write(target, cwd, f"{cmd} into", literal=True)
    if cmd == "mv" or hard_link(cmd, args):
        for a in pa[:-1]:
            check_write(a, cwd, f"{cmd} from", destructive=cmd == "mv")
        _literal_sources(words[:-1], cwd, f"{cmd} from", destructive=cmd == "mv")
