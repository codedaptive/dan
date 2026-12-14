from dan.hooks.words.runner_command import runner_command
from dan.hooks.words.wrapper_options import wrapper_options


def file_runner(words, valued, longs, flags=""):
    """The shell line a runner of the form `RUNNER [options] FILE [command...]` runs (flock, script), from the words
    after its name: the value of its -c (or the long option `longs` maps to "c": --command, attached or not) when one
    stands before FILE or right after it, run by a shell as it is; else the words after FILE as runner_command joins
    them ("" for a lone FILE), the unknown line when one starts with `-`. Options are read before FILE as `valued`,
    `longs` and `flags` say, with `c` taking a value too; one the table does not name makes the line unknown."""
    valued += "c"
    i, opts = wrapper_options(words, 0, valued, "", longs, flags)
    _, after = wrapper_options(words[i + 1:], 0, valued, "", longs, flags)
    line = opts.get("c", after.get("c"))
    return line if line is not None and None not in opts else runner_command(words[i + 1:], opts)
