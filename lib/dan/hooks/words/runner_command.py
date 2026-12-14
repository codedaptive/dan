import shlex

# The line of a runner whose command the guard cannot read: one word holding `$`, which check_command_word refuses
# as a command word in a lane session.
RUNNER_COMMAND = "$RUNNER_COMMAND"


def runner_command(words, opts, join=shlex.join):
    """The line a runner runs: its command words `words` joined by `join` ("" for none), or RUNNER_COMMAND when the
    parse of its options `opts` met one its table does not name (wrapper_options stores it under None), whose value
    it may have read as the command, or when the command position holds a word starting with `-`: a runner reads
    such a word as an option the guard does not know of, or runs a program it cannot tell (`flock FILE -n git ...`)."""
    if None in opts or (words and words[0].startswith("-")):
        return RUNNER_COMMAND
    return join(words)
