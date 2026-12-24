from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.words.xargs_command import XARGS_OPTIONS


def xargs_feeds_children(words: list[str]) -> bool:
    """Whether the commands xargs runs may have a stdin other than /dev/null, from the words after `xargs`:
    -o/--open-tty gives them the terminal, GNU's -a/--arg-file leaves them xargs's own stdin, and an option
    XARGS_OPTIONS does not name may do either."""
    _, opts = wrapper_options(words, 0, *XARGS_OPTIONS)
    return not opts.keys().isdisjoint({"o", "a", None})
