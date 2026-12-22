_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}


def git_options(words):
    """The global options with a value among `words` (words[0] being the git program) as (option, value) pairs in
    order, and the index of the first word after them. `--opt=value` is one word; the options in _VALUED (`man
    git`) take the next word as their value; any other word starting with `-` is a flag."""
    seen = []
    i = 1
    while i < len(words) and words[i].startswith("-"):
        word = words[i]
        option, glued, value = word.partition("=") if word.startswith("--") else (word, "", "")
        if not glued and option in _VALUED and i + 1 < len(words):
            i += 1
            glued, value = "=", words[i]
        if glued:
            seen.append((option, value))
        i += 1
    return seen, i
