from itertools import repeat

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.judge_substitutions import judge_substitutions
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.staff_session import staff_session
from dan.hooks.zone_guard.trailing_comment import trailing_comment
from dan.hooks.zone_guard.unreadable_staff_line import unreadable_staff_line


def refuse_unparsed_line(ctx, cmd, cwd, packages_only, envs, stdin, process):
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
