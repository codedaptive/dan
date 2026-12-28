from functools import partial
from itertools import repeat
from os.path import basename
import re

from dan.hooks.words.literal_words import literal_words
from dan.hooks.zone_guard.config_exports import config_exports
from dan.hooks.zone_guard.segment_prefix import ALLEXPORT, UNREAD_EXPORT, segment_prefix
from dan.hooks.zone_guard.check_split import check_split
from dan.hooks.zone_guard.check_director_segment import check_director_segment
from dan.hooks.zone_guard.check_program import check_program
from dan.hooks.zone_guard.check_staff_write import check_staff_write
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.expansion_targets import expansion_targets
from dan.hooks.zone_guard.enclosed_segments import enclosed_segments
from dan.hooks.zone_guard.held_substitutions import held_substitutions
from dan.hooks.zone_guard.judge_glob_qualifiers import judge_glob_qualifiers
from dan.hooks.zone_guard.judge_segments import judge_segments
from dan.hooks.zone_guard.judge_substitutions import judge_substitutions
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.prefix_folder import prefix_folder
from dan.hooks.zone_guard.quoted_words import quoted_words
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.zone_guard.refuse_prompt_expansion import refuse_prompt_expansion
from dan.hooks.zone_guard.refuse_prompt_setting import refuse_prompt_setting
from dan.hooks.zone_guard.refuse_sourced_tilde import refuse_sourced_tilde
from dan.hooks.zone_guard.shadow_exports import shadow_exports
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.staff_session import staff_session
from dan.hooks.zone_guard.stdin_file import stdin_file
from dan.hooks.words.tilde_quotes import tilde_quotes
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.trailing_comment import trailing_comment
from dan.hooks.zone_guard.unreadable_staff_line import unreadable_staff_line


def _shell_vars(envs):
    return {k: v for k, v in envs.items() if not k.startswith(" ")}


def _check_segment(ctx, seg, cwd, packages_only, outer, config, stdin=None, process=False, handed=None,
                   targets=(), folder_vars=None):
    stdin, process = stdin_file(ctx, seg, cwd, stdin), process or any(re.fullmatch(r"[<>]\(", t) for t in seg)
    raw, redirs = split_redirects(seg)
    for r in redirs:
        (partial(check_staff_write, ctx) if packages_only else partial(check_write, ctx))(r, cwd, "writing")
        refuse_global_gitconfig(ctx, r, cwd, "writing")
    passed = dict(handed or {})
    own, words = segment_prefix(raw, ctx.state.EXPORTED if config is not None else {},
                                ctx.state.LITERAL_WORDS, ctx.state.ASSIGNED, session=ctx.env,
                                passed=passed, targets=targets)
    prefix = raw[:len(raw) - len(words)]
    if packages_only:
        check_director_segment(ctx, redirs, prefix, words, cwd)
    else:
        refuse_prompt_setting(own.get("PS4", ""), words, targets)
    own = (config or {}) | own
    envs = {**outer, **own}
    if " split" in envs:
        check_split(ctx, prefix, words, cwd, packages_only, envs, _shell_vars(envs), stdin, process, passed)
        return cwd
    if not words:
        return cwd
    if " cwd" in envs:
        marked = {UNREAD_EXPORT: "1"} if UNREAD_EXPORT in envs else {}
        _check_segment(ctx, words, prefix_folder(ctx, envs[" cwd"], cwd, prefix), packages_only,
                       _shell_vars(envs) | marked, None, stdin, process, passed, folder_vars=_shell_vars(own))
        return cwd
    program = basename(words[0])
    if program in ("source", "."):
        ctx.state.SOURCED = True
    if program == "git" and ctx.ORC_ZONE:
        refuse_sourced_tilde(ctx, words[1:])
    return check_program(ctx, words, cwd, packages_only, prefix, envs, _shell_vars(envs), passed, stdin, process,
                         {**(folder_vars or {}), **(handed or {}), **own})


def check_command(ctx, cmd, cwd, packages_only=False, envs=None, stdin=None, process=False, handed=None,
                  literal=False, rejoined=False):
    """Raises Denied for the first part of the shell command `cmd`, run from `cwd`, that the guard refuses. With
    packages_only, judge writes against workshop and request docs protections instead of lane rules.
    envs is the VAR=value environment `cmd` inherits from the segment that runs
    it: it reaches the package-manager check, under each segment's own prefix (which wins). handed is the prefix that
    segment hands `cmd`'s commands (handed_prefix: the VAR= and unknown wrapper option of an env -C or sudo -D, a line
    it runs through env -S, sudo/doas -s, sudo -i, a shell's -c or a runner, or an eval): every other check sees it
    under each segment's own prefix (which wins). stdin and process are what patch and git apply read from the segment
    that runs `cmd` (_check_segment); judge_segments gives each segment the stdins it may have and its other readings.
    The inner command of each command substitution (substitutions: backticks and `$( )`, double-quoted ones included) is
    judged under every folder judged on the line plus `cwd`, with the stdins of the segment holding it. Without a
    known segment with stdins, it keeps all judged pairs plus (`cwd`, `stdin`). After a folder the guard
    cannot know (cwd None, as after `cd $VAR`) a relative path is judged as check_write judges it: refused for a lane,
    left alone for the orchestrator's zone. How a substitution the guard cannot read, and a line with too many to judge,
    are handled: judge_substitutions; its budget counts the whole top-level call, so the outermost check_command starts
    it at 0 and every inner command it judges, at any depth, adds to it. rejoined says `cmd` was put together from the
    words of the line that runs it, not read by a shell as text (quoted_words).

    A line tokens() cannot read is refused on lanes and staff seats. Under packages_only, judge substitutions first,
    then name any protected workshop or request file; an unwalled lane's line is then let through. A trailing comment
    gets a hint to drop it; on lanes that hint precedes substitution checks."""
    if not ctx.state._depth:
        ctx.state.TOP_LEVEL_COMMAND = cmd
        ctx.state.SUBSTITUTIONS_JUDGED = 0
        ctx.state.ASSIGNED = {}
        ctx.state.SOURCED = False
        ctx.state.EXPORTED = {}
    exported = ctx.state.EXPORTED
    try:
        with shadow_exports(ctx.state, _shell_vars(handed or {}), ctx.env) as apply_prefix:
            _check_line(ctx, cmd, cwd, packages_only, envs, stdin, process, handed, literal, rejoined, apply_prefix)
    finally:
        for name, value in _shell_vars(ctx.state.EXPORTED).items():
            exported[name] = value if exported.get(name, value) == value else "$" + name
        if ALLEXPORT in ctx.state.EXPORTED:
            exported[ALLEXPORT] = "1"
        ctx.state.EXPORTED = exported


def _check_line(ctx, cmd, cwd, packages_only, envs, stdin, process, handed, literal, rejoined, apply_prefix):
    refuse_prompt_expansion(cmd)
    try:
        toks = tokens(cmd)
    except ValueError:
        comment = trailing_comment(cmd)
        if packages_only or not comment:
            judge_substitutions(ctx, cmd, repeat([(cwd, stdin)]), packages_only, envs, process)
        if packages_only and (reason := unreadable_staff_line(ctx, cmd, cwd)):
            deny(PKG_ROUTE + reason)
        if packages_only and not staff_session(ctx):
            log(ctx, "parse_fail_open", cmd[:200].replace("\n", " "))
            return
        log(ctx, "parse_refused_comment" if comment else "parse_refused", cmd[:200].replace("\n", " "))
        if comment:
            deny("the guard could not read this command line because of its trailing `#` comment; drop the comment "
                 "or quote it")
        deny("the guard could not read this command line (an unclosed quote, or a $'...' holding an escaped quote); "
             "quote it with '...' or \"...\", or put the text in a file")
    judged = []
    config = config_exports(toks) if ctx.state._depth == 1 else {}
    apply_prefix()
    ctx.state.EXPORTED.update(config)

    def judge(seg, here, sin):
        judged.append((here, sin))
        return _check_segment(ctx, seg, here, packages_only, envs or {}, config, sin, process, handed,
                              targets.get(tuple(seg), ()))

    previous = ctx.state.TILDE_QUOTES, ctx.state.QUOTED_WORDS, ctx.state.LITERAL_WORDS
    ctx.state.TILDE_QUOTES = tilde_quotes(cmd, toks, literal=literal)
    ctx.state.QUOTED_WORDS = quoted_words(cmd, toks, ctx.state.QUOTED_WORDS, rejoined=rejoined)
    literals = literal_words(cmd, toks)
    ctx.state.LITERAL_WORDS = literals & ctx.state.LITERAL_WORDS if rejoined else literals
    try:
        targets = expansion_targets(toks, ctx.state.LITERAL_WORDS, cmd)
        stdins = judge_segments(ctx, toks, cwd, stdin, judge, enclosed_segments(cmd))
    finally:
        ctx.state.TILDE_QUOTES, ctx.state.QUOTED_WORDS, ctx.state.LITERAL_WORDS = previous
    pairs = held_substitutions(cmd).pairs(stdins, [*judged, (cwd, stdin)])
    judge_substitutions(ctx, cmd, pairs, packages_only, envs, process)
    judge_glob_qualifiers(ctx, cmd, [*judged, (cwd, stdin)], packages_only, envs, process, handed)
