_EXECS = {"-exec", "-execdir", "-ok", "-okdir"}
# The path find puts for `{}`, unknown to the guard: one word holding `$`, which zone_ref and the git subcommand
# check take as unknown.
PATH = "$FIND_PATH"


def find_commands(words, envs):
    """The commands find's -exec, -execdir, -ok and -okdir actions run, wherever they sit in `words` (find's words
    after `find`, or the rest of a find that tokens() split at its `\\;`), each up to its `;` or its `{} +`, or to the
    end of `words` (the split cut its `;`), with each `{}` read as PATH. -execdir and -okdir run in the found file's
    folder, which the guard cannot know: " cwd" gets a value holding `$`."""
    commands, i = [], 0
    while i < len(words):
        word, i = words[i], i + 1
        if word not in _EXECS:
            continue
        if word.endswith("dir"):
            envs[" cwd"] = "$FIND_DIR"
        start = i
        while i < len(words) and words[i] != ";" and not (words[i] == "+" and words[i - 1] == "{}"):
            i += 1
        if i > start:
            commands.append([w.replace("{}", PATH) for w in words[start:i]])
        i += 1
    return commands
