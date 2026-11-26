from zone_guard import state
from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny
from zone_guard.inner_git import INPUT
from zone_guard.lane_session import lane_session
from zone_guard.shell_rewrites import shell_rewrites


def check_command_word(word):
    """In a lane session, refuses the command word `word` (the first word after strip_prefix) when the shell rewrites
    it (shell_rewrites: `$G`, a backtick, `gi[t]`, `g{i,}t`, `=git`): the shell picks the program, so the guard cannot
    tell what runs. Inside an inner_git re-feed whose argument holds no `{...}` the shell runs commands in (inner_git's
    _GROUP), with state.REFEED set, inner_git's own INPUT is not refused as a command word, except that inner_git
    refuses, with this function's text, a segment INPUT leads with any other word after it (placeholder_program:
    `{} branch -D zone/b`, since the runner supplies the program). A re-feed whose argument holds one is judged as
    any line, INPUT refused here. The orchestrator session is not judged."""
    if lane_session() and shell_rewrites(word) and not (state.REFEED and word == INPUT):
        deny(GIT_ROUTE + f"the command word `{word}` is rewritten by the shell, so the guard cannot tell what it "
             "runs; name the program")
