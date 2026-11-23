from zone_guard.shell_keywords import KEYWORDS


def strip_keywords(words):
    """`words` without the KEYWORDS words at its front, so the first word left is the command that runs (`then rm f`
    runs rm). A `-p` after `time` is dropped too, since bash reads it as part of the `time` reserved word; a `--`
    after `time` stays, since bash and zsh run it as the command. zsh's `repeat` is dropped with the word after it,
    its count (`repeat 1 cp a b` runs cp)."""
    i = 0
    while i < len(words):
        if words[i] == "repeat":
            i += 2
        elif words[i] == "time":
            i += 1 + (words[i + 1:i + 2] == ["-p"])
        elif words[i] in KEYWORDS:
            i += 1
        else:
            break
    return words[i:]
