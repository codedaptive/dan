from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

# The words a runner the guard does not know may fill in or append at run time (parallel's `{}` and `:::` words, a
# loop's item): one word holding `$`, which zone_ref and the subcommand checks take as unknown.
INPUT = "$RUNNER_INPUT"


def check_command_word(ctx, word):
    """In a lane session, refuses the command word `word` (the first word after strip_prefix) when the shell rewrites
    it (shell_rewrites: `$G`, a backtick, `gi[t]`, `g{i,}t`, `=git`): the shell picks the program, so the guard cannot
    tell what runs. Inside an inner_git re-feed whose argument holds no `{...}` the shell runs commands in (inner_git's
    _GROUP), with ctx.state.REFEED set, inner_git's own INPUT is not refused as a command word, except that inner_git
    refuses, with this function's text, a segment INPUT leads with any other word after it (placeholder_program:
    `{} branch -D zone/b`, since the runner supplies the program). A re-feed whose argument holds one is judged as
    any line, INPUT refused here. The orchestrator session is not judged."""
    if lane_session(ctx) and shell_rewrites(word) and not (ctx.state.REFEED and word == INPUT):
        deny(GIT_ROUTE + f"the command word `{word}` is rewritten by the shell, so the guard cannot tell what it "
             "runs; name the program")
