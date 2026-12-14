from dan.hooks.words.shell_keywords import KEYWORDS

# zsh's noglob is kept: it turns globbing off for the command after it, which cd_move and check_command's env -C
# folder read from the prefix strip_prefix drops (it drops noglob as a wrapper).
_STRIPPED = KEYWORDS - {"noglob"}


def strip_keywords(words):
    """`words` without the KEYWORDS words at its front but noglob (_STRIPPED), so the first word left is the command
    that runs (`then rm f` runs rm) or a noglob before it. A `-p` after `time` is dropped too, since bash reads it as
    part of the `time` reserved word; a `--` after `time` stays, since bash and zsh run it as the command. zsh's
    `repeat` is dropped with the word after it, its count (`repeat 1 cp a b` runs cp)."""
    i = 0
    while i < len(words):
        if words[i] == "repeat":
            i += 2
        elif words[i] == "time":
            i += 1 + (words[i + 1:i + 2] == ["-p"])
        elif words[i] in _STRIPPED:
            i += 1
        else:
            break
    return words[i:]
