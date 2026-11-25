from zone_guard.shell_rewrites import shell_rewrites


def jj_rewritten_word(words):
    """The refusal text for a jj command (`words` from the command word on, as zone_bookmark_words gives them) whose
    command word, or bookmark subcommand word after `jj bookmark` (or `b`), the shell rewrites (shell_rewrites:
    `jj $S delete zone/x`, `jj bookmark $S zone/x`): the guard cannot tell which command runs, so it cannot tell
    whether it moves a zone bookmark. None for any other."""
    sub = next((w for w in words[1:] if not w.startswith("-")), "") if words[:1] in (["bookmark"], ["b"]) else ""
    word = next((w for w in (words[:1] + [sub]) if shell_rewrites(w)), None)
    if word is None:
        return None
    return (f"jj `{word}`: the shell rewrites this command word before jj reads it, so the guard cannot tell which "
            "jj command runs; write it out")
