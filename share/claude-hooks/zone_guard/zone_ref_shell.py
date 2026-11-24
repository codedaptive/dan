import re

from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny

# A zone ref in a shell alias's text: `zone/` (any case) starting a word or a refspec part, after an optional
# refs/heads/ or heads/.
# The match runs to the end of the word (whitespace, a quote, a backtick or a shell operator ends it), so the
# refusal can name the ref.
_ZONE_TEXT = re.compile(r"(?<![\w/.-])(?:refs/heads/|heads/)?zone/[^\s'\"`;|&()<>]*", re.IGNORECASE)


def zone_ref_shell(name, text):
    """Refuses (deny) the shell alias `name` (git's `!` alias) when its text `text` names a zone ref: the hook
    cannot read the shell command it runs, so naming one is enough."""
    found = _ZONE_TEXT.search(text)
    if found:
        deny(GIT_ROUTE + f"git alias `{name}` runs a shell command on `{found.group()}`: a lane may not move its zone ref "
             "(the guard's generated-write check reads the request's base from it)")
