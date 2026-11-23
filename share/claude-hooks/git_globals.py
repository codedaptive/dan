"""git's global options, the words between `git` and its subcommand; git_folder.py and harness_guard/part_target.py
use it."""

# The global options that take the next word as their value (`man git`, SYNOPSIS and OPTIONS). Any other word starting with `-`
# is one word: a flag (--no-pager, --bare, --exec-path...) or a long option with its value after `=`.
_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}


def git_globals(words):
    """git's global options in `words`, words[0] being the git program: the `-C` values in order, the --git-dir and
    --work-tree values in order (`--git-dir D` or `--git-dir=D`), and the index of the subcommand, len(words) when
    there is none (a bare `git`, or a value-taking option as the last word)."""
    chdirs, trees = [], []
    found = {"-C": chdirs, "--git-dir": trees, "--work-tree": trees}
    i = 1
    while i < len(words) and words[i].startswith("-"):
        word = words[i]
        option, glued, value = word.partition("=") if word.startswith("--") else (word, "", "")
        if not glued and option in _VALUED:
            if i + 1 == len(words):
                return chdirs, trees, len(words)
            i += 1
            glued, value = "=", words[i]
        if glued and option in found:
            found[option].append(value)
        i += 1
    return chdirs, trees, i
