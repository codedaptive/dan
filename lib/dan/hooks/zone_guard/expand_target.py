from dan.hooks.words.shell_value import shell_value
from dan.hooks.session_prefix import SESSION_PREFIX


def expand_target(ctx, word):
    """The path word names, as the guard reads it: a word holding no `$` as it is, a backtick in it included; else
    each $NAME and ${NAME} of HOME and the session's own variables (env_name's prefix) expanded from this hook's
    environment (the session's shell starts from the same one, and the guard tracks no assignments, so no other name
    is known). None when a `$` or a backtick is still in it after that: the path is unknown, and write_target refuses
    it as a lane's write target."""
    if "$" not in word:
        return word
    known = {k: v for k, v in ctx.env.items() if k == "HOME" or k.startswith(SESSION_PREFIX)}
    return shell_value(word, known)
