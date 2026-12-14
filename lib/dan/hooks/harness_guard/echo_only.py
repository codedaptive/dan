import os

from dan.hooks.harness_guard.command_start import command_start

# What starts a command or process substitution, which runs a command of its own whatever runs the part.
_SUBSTITUTIONS = ("$(", "`", "<(", ">(")


def echo_only(plain: list[str], words: list[str]) -> bool:
    """Whether the part whose words are `words` runs echo or printf (the basename of its plain words' command word,
    after any leading shell keywords, command_start), which write no file of their own, and none of its words holds
    a substitution (_SUBSTITUTIONS) as real characters; a quoted one is a stand-in (quoted_literal), which runs
    nothing."""
    start = command_start(plain)
    return (start < len(plain) and os.path.basename(plain[start]) in ("echo", "printf")
            and not any(s in word for word in words for s in _SUBSTITUTIONS))
