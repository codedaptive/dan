from dan.hooks.zone_guard.glued_tilde import glued_tilde


def git_apply_args(args):
    """git apply's arguments `args` read: its patch files (every non-option word, every word after "--", and "-"),
    its -p value (the last; None when there is none) and its --directory root, the option given by any prefix of
    at least `--d`, a glued value read as glued_tilde does ("" when there is none)."""
    files, p, root, i = [], None, "", 0
    while i < len(args):
        w = args[i]
        i += 1
        if w == "--":
            files += args[i:]
            break
        name, eq, value = w.partition("=")
        directory = len(name) >= 3 and "--directory".startswith(name)
        if w == "-p" and i < len(args):
            p, i = args[i], i + 1
        elif directory and not eq and i < len(args):
            root, i = args[i], i + 1
        elif w.startswith("-p") and len(w) > 2:
            p = w[2:]
        elif directory and eq:
            root = glued_tilde(value)
        elif w == "-" or not w.startswith("-"):
            files.append(w)
    return files, p, root
