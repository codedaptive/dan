import os
import re

from dan.hooks.words.brace_words import brace_words
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.copy_destination import copy_destination
from dan.hooks.zone_guard.expand_target import expand_target
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.hard_link import hard_link
from dan.hooks.zone_guard.holds_zone import holds_zone
from dan.hooks.zone_guard.literal_paths import literal_paths
from dan.hooks.zone_guard.copy_operands import copy_operands
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.reaches_allow_file import reaches_allow_file
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.split_rsync_writes import split_rsync_writes


def _landings(dest, srcs):
    """dest/basename(src) for each source; a source whose braces give too many words to expand (brace_words) lands
    whole, its braces kept, so write_target refuses it."""
    return [os.path.join(dest, s if brace_words(s) is None else os.path.basename(s)) for s in srcs]


def _spread(ctx, words, cwd):
    """`words` as the shell hands them on: each replaced by the words its braces expand to (brace_words), one with too
    many to expand kept as written; and each of those but the destination's by the files its pattern matches
    (glob_matches, after expand_target), a word unknown, matching nothing or past either of glob_matches' caps kept
    as written, so write_target refuses it wherever check_write judges it as a write. The destination stays a
    pattern, so check_write judges it at every file it matches, whichever of them the shell makes the destination."""
    spread = []
    for i, word in enumerate(words):
        for w in brace_words(word) or [word]:
            known = expand_target(ctx, w)
            matches = None if i == len(words) - 1 or known is None else glob_matches(ctx, known, cwd)
            spread += matches if isinstance(matches, list) and matches else [w]
    return spread


def _targets(ctx, cmd, pa, cwd):
    """The paths a copy, move or link of the path args pa writes, as check_write is to judge them. Two or more path
    args into an existing folder that holds the zone or reaches the allow list: each landing name dest/basename(src)
    (a source ending in "/" lands as the folder itself; a pattern source that matched nothing lands as a pattern,
    which write_target refuses). A destination write_target cannot read (a backtick, a `$` still unknown after
    expand_target) is judged alone, and refused there. ditto merges a folder's contents onto the destination, so it
    is judged there alone, as is any other destination, a one-path ln's ./basename(SRC) (_one_path_ln) among them."""
    dest, srcs = pa[-1], pa[:-1]
    known = expand_target(ctx, dest)
    if cmd == "ditto" or not srcs or known is None or "`" in dest:
        return [dest]
    dp = resolve(ctx, known, cwd) if cwd or os.path.isabs(known) else None
    if dp and ctx.isdir(dp) and (holds_zone(ctx, dp) or reaches_allow_file(ctx, dp)):
        return _landings(dp, srcs)
    return [dest]


def _one_path_ln(words, pa):
    """(words, pa) with the destination a one-path ln (`ln SRC`, `ln -s SRC`) creates added: ./basename(SRC), in the
    folder it runs from (a source ending in "/" names the folder itself)."""
    dest = copy_destination("ln", pa)
    return words + [dest], pa + [dest]


def _literal_sources(ctx, words, cwd, how, destructive=False):
    """Judges, with check_write, each word of `words` with expanding braces read with its braces kept
    (literal_paths), as a written source: the guard cannot tell a quoted `'{a,b}'` from an unquoted one."""
    for word in words:
        for p in literal_paths(ctx, word, cwd):
            check_write(ctx, p, cwd, how, literal=True, destructive=destructive)


def _glued(ctx, arg):
    if quoted_tilde(ctx, arg):
        return glued_tilde(arg)
    return re.sub(r"^(--[^=]+=|-[A-Za-z]+)~", r"\1./~", arg) if arg.startswith("-") else arg


def check_copy(ctx, cmd, args, cwd):
    for option, path in split_rsync_writes(cmd, args)[0]:
        check_write(ctx, path, cwd, f"{cmd} {option} into")
    _check_copy(ctx, cmd, args, cwd)
    glued = [_glued(ctx, a) for a in args]
    if glued != args:
        _check_copy(ctx, cmd, glued, cwd)


def _check_copy(ctx, cmd, args, cwd):
    """Check lane writes to copy, move and link destinations or landing names, including the implicit name
    of a one-path ln and explicit target directories. Check sources too for moves and hard links.
    Consider both expanded and literal braces."""
    words = copy_operands(cmd, args)
    pa = _spread(ctx, words, cwd)
    if cmd == "link":
        for a in pa:
            check_write(ctx, a, cwd, "link")
        _literal_sources(ctx, words, cwd, "link")
        return
    if not pa:
        return
    if cmd == "ln" and len(pa) == 1:
        words, pa = _one_path_ln(words, pa)
    for target in _targets(ctx, cmd, pa, cwd):
        check_write(ctx, target, cwd, f"{cmd} into")
    for dest in literal_paths(ctx, words[-1], cwd):
        for target in _targets(ctx, cmd, pa[:-1] + [dest], cwd):
            check_write(ctx, target, cwd, f"{cmd} into", literal=True)
    if cmd == "mv" or hard_link(cmd, args):
        for a in pa[:-1]:
            check_write(ctx, a, cwd, f"{cmd} from", destructive=cmd == "mv")
        _literal_sources(ctx, words[:-1], cwd, f"{cmd} from", destructive=cmd == "mv")
