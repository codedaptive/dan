from zone_guard.shell_keywords import KEYWORDS


def strip_keywords(words):
    """`words` without the KEYWORDS words at its front, so the first word left is the command that runs (`then rm f`
    runs rm). After `time`, its `-p` and then a `--` are dropped too: bash reads them as part of the `time` reserved
    word, and the command follows them."""
    i = 0
    while i < len(words) and words[i] in KEYWORDS:
        i += 1
        if words[i - 1] == "time":
            i += words[i:i + 1] == ["-p"]
            i += words[i:i + 1] == ["--"]
    return words[i:]
