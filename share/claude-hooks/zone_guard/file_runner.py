import shlex

from zone_guard.wrapper_options import wrapper_options


def file_runner(words, valued, longs):
    """The shell line a runner of the form `RUNNER [options] FILE [command...]` runs (flock, script), from the words
    after its name: the value of its -c (or the long option `longs` maps to "c": --command, attached or not) when one
    stands before FILE or right after it, run by a shell as it is; else the words after FILE, shlex-joined (""
    for a lone FILE). Options are read before FILE as `valued` and `longs` say, with `c` taking a value too."""
    valued += "c"
    i, opts = wrapper_options(words, 0, valued, "", longs)
    _, after = wrapper_options(words[i + 1:], 0, valued, "", longs)
    line = opts.get("c", after.get("c"))
    return line if line is not None else shlex.join(words[i + 1:])
