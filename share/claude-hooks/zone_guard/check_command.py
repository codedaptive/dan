import os
import re

from joined_line import joined_line
from strip_prefix import strip_prefix
from zone_guard import state
from zone_guard.cd_folder import cd_folder
from zone_guard.check_program import check_program
from zone_guard.check_staff_write import check_staff_write
from zone_guard.check_write import check_write
from zone_guard.config import PKG_ROUTE, SWT
from zone_guard.deny import deny
from zone_guard.handed_prefix import handed_prefix
from zone_guard.judge_segments import judge_segments
from zone_guard.judge_substitutions import judge_substitutions
from zone_guard.log import log
from zone_guard.split_redirects import split_redirects
from zone_guard.stdin_file import stdin_file
from zone_guard.tokens import tokens
from zone_guard.trailing_comment import trailing_comment
from zone_guard.unreadable_staff_line import unreadable_staff_line


def _shell_vars(envs):
    """envs without strip_prefix's keys, which start with a space (" cwd", " split", " shell": env -C and -S, sudo -D,
    -s and -i; " unknown option"): the VAR=value pairs a command it runs inherits."""
    return {k: v for k, v in envs.items() if not k.startswith(" ")}


_depth = 0


def _check_segment(seg, cwd, packages_only, outer, stdin=None, process=False, handed=None):
    stdin, process = stdin_file(seg, cwd, stdin), process or any(re.fullmatch(r"[<>]\(", t) for t in seg)
    raw, redirs = split_redirects(seg)
    for r in redirs:
        (check_staff_write if packages_only else check_write)(r, cwd, "writing")
    own, words = strip_prefix(raw)
    prefix = raw[:len(raw) - len(words)]
    envs, passed = {**outer, **own}, {**(handed or {}), **handed_prefix(own)}
    if " split" in envs:
        here = _folder(envs.get(" cwd"), cwd, prefix)
        for line in (envs[" split"], envs.get(" shell")):
            if line is not None:
                check_command(joined_line(line, words), here, packages_only, _shell_vars(envs), stdin,
                              process, passed)
        return cwd
    if not words:
        return cwd
    if " cwd" in envs:
        _check_segment(words, _folder(envs[" cwd"], cwd, prefix), packages_only, _shell_vars(envs), stdin, process,
                       passed)
        return cwd
    return check_program(words, cwd, packages_only, prefix, envs, _shell_vars(envs), passed, stdin, process,
                         {**(handed or {}), **own})


def _folder(d, cwd, prefix):
    """The folder an env -C or sudo -D folder `d` (None when there is none: `cwd`) runs its command in, from `cwd`:
    None when it holds `$` (sudo -i's `$HOME`, sudo -R's `$CHROOT`) or a backtick, else cd_folder's, globbing off
    behind noglob."""
    if d is None or "$" in d or "`" in d:
        return cwd if d is None else None
    return cd_folder(d, cwd or SWT, cwd, "noglob" not in map(os.path.basename, prefix))


def check_command(cmd, cwd, packages_only=False, envs=None, stdin=None, process=False, handed=None):
    """Raises Denied for the first part of the shell command `cmd`, run from `cwd`, that the guard refuses. With
    packages_only, judge writes against workshop and request docs protections instead of lane rules.
    envs is the VAR=value environment `cmd` inherits from the segment that runs
    it: it reaches the package-manager check, under each segment's own prefix (which wins). handed is the prefix that
    segment hands `cmd`'s commands (handed_prefix: the VAR= and unknown wrapper option of an env -C or sudo -D, a line
    it runs through env -S, sudo/doas -s, sudo -i, a shell's -c or a runner, or an eval): every other check sees it
    under each segment's own prefix (which wins). stdin and process are what patch and git apply read from the segment
    that runs `cmd` (_check_segment); judge_segments gives each segment the stdins it may have and its other readings.
    The inner command of each command substitution (substitutions: backticks and `$( )`, double-quoted ones included) is
    judged as a line of its own under every folder and stdin a segment of `cmd` was judged under, and under `cwd` and
    `stdin`; that over-judges a substitution against the other segments' folders and stdins. After a folder the guard
    cannot know (cwd None, as after `cd $VAR`) a relative path is judged as check_write judges it: refused for a lane,
    left alone for the orchestrator's zone. How a substitution the guard cannot read, and a line with too many to judge,
    are handled: judge_substitutions; its budget counts the whole top-level call, so the outermost check_command starts
    it at 0 and every inner command it judges, at any depth, adds to it.

    A line tokens() cannot read (an unclosed quote, or a `$'...'` holding an escaped quote) is refused outside
    packages_only: with a hint to drop the comment when it holds a `#` that may start one (trailing_comment), else
    after its substitutions are judged under `cwd` and `stdin`, so a refusal of one of them names it. Under
    packages_only, judge substitutions first, then refuse lines naming workshop entries or request docs
    protected from this seat."""
    global _depth
    if not _depth:
        state.TOP_LEVEL_COMMAND = cmd
        state.SUBSTITUTIONS_JUDGED = 0
    _depth += 1
    try:
        _check_line(cmd, cwd, packages_only, envs, stdin, process, handed)
    finally:
        _depth -= 1


def _check_line(cmd, cwd, packages_only, envs, stdin, process, handed):
    try:
        toks = tokens(cmd)
    except ValueError:
        if trailing_comment(cmd) and not packages_only:
            log("parse_refused_comment", cmd[:200].replace("\n", " "))
            deny("the guard could not read this command line because of its trailing `#` comment; drop the comment "
                 "or quote it")
        judge_substitutions(cmd, [(cwd, stdin)], packages_only, envs, process)
        if packages_only:
            if reason := unreadable_staff_line(cmd, cwd):
                deny(PKG_ROUTE + reason)
            log("parse_fail_open", cmd[:200].replace("\n", " "))
            return
        log("parse_refused", cmd[:200].replace("\n", " "))
        deny("the guard could not read this command line (an unclosed quote, or a $'...' holding an escaped quote); "
             "quote it with '...' or \"...\", or put the text in a file")
    judged = []

    def judge(seg, here, sin):
        judged.append((here, sin))
        return _check_segment(seg, here, packages_only, envs or {}, sin, process, handed)

    judge_segments(toks, cwd, stdin, judge)
    judge_substitutions(cmd, [*judged, (cwd, stdin)], packages_only, envs, process)
