import os

from harness_guard.literal_text import literal_text


def resolve(p, cwd):
    """The real path `p` names from the folder `cwd`: its leading `~` expanded first, so a quoted one (a stand-in,
    quoted_literal) names a folder called `~`, then its stand-ins turned back (literal_text), then joined, normalised
    and resolved, so a literal `{a,b}` folder that is a symlink is followed."""
    p = literal_text(os.path.expanduser(str(p)))
    if not os.path.isabs(p):
        p = os.path.join(cwd or os.getcwd(), p)
    return os.path.realpath(os.path.normpath(p))
