from collections import ChainMap
from functools import partial
import os
import re

from dan.hooks.words.exports import exports
from dan.hooks.words.joined_line import joined_line
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.carried_exports import CarriedExports
from dan.hooks.zone_guard.cd_folder import cd_folder
from dan.hooks.zone_guard.check_director_segment import check_director_segment
from dan.hooks.zone_guard.check_memory_reads import check_memory_reads
from dan.hooks.zone_guard.check_program import check_program
from dan.hooks.zone_guard.check_staff_write import check_staff_write
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.handed_prefix import handed_prefix
from dan.hooks.zone_guard.judge_segments import judge_segments
from dan.hooks.zone_guard.judge_substitutions import judge_substitutions
from dan.hooks.zone_guard.literal_folder import literal_folder
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.read_only_unreadable import read_only_unreadable
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.stdin_file import stdin_file
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.trailing_comment import trailing_comment
from dan.hooks.zone_guard.unreadable_staff_line import unreadable_staff_line


def _shell_vars(envs):
    """envs without strip_prefix's keys, which start with a space (" cwd", " split", " shell": env -C and -S, sudo -D,
    -s and -i; " unknown option"): the VAR=value pairs a command it runs inherits."""
    return {k: v for k, v in envs.items() if not k.startswith(" ")}


def _expanded(ctx, own, outer, cwd):
    """strip_prefix's reading `own` with each VAR= value expanded where the outer shell expands it, in the folder `cwd`,
    from the ones before it, then `outer`, then the hook's environment (exports): what an inner command inherits. A
    value that cannot be known stays as written, and a literal `$` stays escaped for the readers that expand again."""
    words = [f"{name}={value}" for name, value in own.items() if not name.startswith(" ")]
    variables = ChainMap(outer, {"PWD": cwd or ctx.SWT}, ctx.env)
    return {**own, **exports(words, variables, lambda value: value.replace("$", r"\$"))}


def _check_segment(ctx, seg, cwd, packages_only, outer, stdin=None, process=False, handed=None):
    stdin, process = stdin_file(ctx, seg, cwd, stdin), process or any(re.fullmatch(r"[<>]\(", t) for t in seg)
    raw, redirs = split_redirects(seg)
    for r in redirs:
        (partial(check_staff_write, ctx) if packages_only else partial(check_write, ctx))(r, cwd, "writing")
    check_memory_reads(ctx, [seg[i + 1] for i in range(len(seg) - 1) if seg[i] == "<"], cwd)
    own, words = strip_prefix(raw)
    prefix = raw[:len(raw) - len(words)]
    if packages_only:
        check_director_segment(ctx, redirs, prefix, words, cwd)
    given = _expanded(ctx, own, outer, cwd)
    envs, inherited = {**outer, **own}, _shell_vars({**outer, **given})
    passed = {**(handed or {}), **handed_prefix(given)}
    if " split" in envs:
        here = _folder(ctx, envs.get(" cwd"), cwd, prefix)
        for line in (envs[" split"], envs.get(" shell")):
            if line is not None:
                check_command(ctx, joined_line(line, words), here, packages_only, inherited, stdin, process, passed)
        return cwd
    if not words:
        return cwd
    if " cwd" in envs:
        _check_segment(ctx, words, _folder(ctx, envs[" cwd"], cwd, prefix), packages_only, inherited, stdin, process, passed)
        return cwd
    return check_program(ctx, words, cwd, packages_only, prefix, envs, inherited, passed, stdin, process,
                         {**(handed or {}), **own}, line_env=outer, own=own)


def _folder(ctx, d, cwd, prefix):
    """The folder an env -C or sudo -D folder `d` (None when there is none: `cwd`) runs its command in, from `cwd`:
    None when literal_folder cannot know it (sudo -i's `$HOME`, sudo -R's `$CHROOT`, a backtick), else cd_folder's,
    globbing off behind noglob."""
    if d is None:
        return cwd
    folder = literal_folder(d)
    if folder is None:
        return None
    return cd_folder(ctx, folder, cwd or ctx.SWT, cwd, "noglob" not in map(os.path.basename, prefix))


def check_command(ctx, cmd, cwd, packages_only=False, envs=None, stdin=None, process=False, handed=None):
    """Raises Denied for the first part of the shell command `cmd`, run from `cwd`, that the guard refuses. With
    packages_only, judge writes against workshop and request docs protections instead of lane rules.
    envs is the VAR=value environment `cmd` inherits from the segment that runs
    it, under each segment's own prefix (which wins). handed is the prefix that
    segment hands `cmd`'s commands (handed_prefix: the VAR= and unknown wrapper option of an env -C or sudo -D, a line
    it runs through env -S, sudo/doas -s, sudo -i, a shell's -c or a runner, or an eval): every other check sees it
    under each segment's own prefix (which wins). stdin and process are what patch and git apply read from the segment
    that runs `cmd` (_check_segment); judge_segments gives each segment the stdins it may have and its other readings.
    What a segment exports or assigns is carried to every later segment and to the line's substitutions, each judged
    under every reading CarriedExports gives, in envs and handed alike.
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
    if not ctx.state._depth:
        ctx.state.TOP_LEVEL_COMMAND = cmd
        ctx.state.SUBSTITUTIONS_JUDGED = 0
    ctx.state._depth += 1
    try:
        _check_line(ctx, cmd, cwd, packages_only, envs, stdin, process, handed)
    finally:
        ctx.state._depth -= 1


def _check_line(ctx, cmd, cwd, packages_only, envs, stdin, process, handed):
    try:
        toks = tokens(cmd)
    except ValueError:
        if trailing_comment(cmd) and not packages_only:
            log(ctx, "parse_refused_comment", cmd[:200].replace("\n", " "))
            deny("the guard could not read this command line because of its trailing `#` comment; drop the comment "
                 "or quote it")
        judge_substitutions(ctx, cmd, [(cwd, stdin)], packages_only, envs, process, handed)
        if packages_only:
            if reason := read_only_unreadable(ctx) or unreadable_staff_line(ctx, cmd, cwd):
                deny(PKG_ROUTE + reason)
            log(ctx, "parse_fail_open", cmd[:200].replace("\n", " "))
            return
        log(ctx, "parse_refused", cmd[:200].replace("\n", " "))
        deny("the guard could not read this command line (an unclosed quote, or a $'...' holding an escaped quote); "
             "quote it with '...' or \"...\", or put the text in a file")
    judged = []
    envs, handed = envs or {}, handed or {}
    carried = CarriedExports(envs, ctx.env)

    def judge(seg, here, sin):
        judged.append((here, sin))
        folders = [_check_segment(ctx, seg, here, packages_only, {**envs, **variant}, sin, process,
                                  {**handed, **variant}) for variant in carried.variants()]
        return folders[0]

    judge_segments(ctx, toks, cwd, stdin, judge, carried.carry)
    for variant in carried.variants():
        judge_substitutions(ctx, cmd, [*judged, (cwd, stdin)], packages_only, {**envs, **variant}, process,
                            {**handed, **variant})
