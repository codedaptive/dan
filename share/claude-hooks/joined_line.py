import shlex


def joined_line(line, words):
    """The shell line `line` with `words` after it, each shell-quoted. Only an env -S line leaves words (its arguments);
    the line of sudo/doas -s, sudo -i or a runner (bash -c, xargs, find -exec...) holds all its words: `words` is []."""
    return " ".join([line, *map(shlex.quote, words)])
