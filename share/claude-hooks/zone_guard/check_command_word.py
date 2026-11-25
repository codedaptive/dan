from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny
from zone_guard.lane_session import lane_session
from zone_guard.shell_rewrites import shell_rewrites


def check_command_word(word):
    """In a lane session, refuses the command word `word` (the first word after strip_prefix) when the shell rewrites
    it (shell_rewrites: `$G`, a backtick, `gi[t]`, `g{i,}t`, `=git`): the shell picks the program, so the guard cannot
    tell what runs. The orchestrator session is not judged."""
    if lane_session() and shell_rewrites(word):
        deny(GIT_ROUTE + f"the command word `{word}` is rewritten by the shell, so the guard cannot tell what it "
             "runs; name the program")
