import os

from codegraph_first.code_target import code_target
from codegraph_first.symbolish import symbolish

_SEARCH = {"rg", "grep", "egrep", "fgrep", "ggrep"}
# rg options that take a value (so the next word is not the pattern or a path)
_RG_VAL = {"-e", "--regexp", "-f", "--file", "-g", "--glob", "--iglob", "-t", "--type", "-T", "--type-not", "-m",
          "--max-count", "-A", "-B", "-C", "--after-context", "--before-context", "--context", "-M", "--max-columns",
          "--max-depth", "-d", "--maxdepth", "-j", "--threads", "-r", "--replace", "--sort", "--sortr", "--color",
          "--colors", "--encoding", "-E", "--type-add", "--pre", "--pre-glob", "--max-filesize", "--path-separator"}
_GREP_VAL = {"-e", "-f", "-m", "-A", "-B", "-C", "--include", "--exclude", "--exclude-dir", "--max-count", "-d", "-D",
            "--color", "--label"}


def examine(words, piped):
    """None, or (pattern) when this segment is a code-symbol search by rg/grep."""
    cmd = os.path.basename(words[0])
    if cmd not in _SEARCH:
        return None
    vals = _RG_VAL if cmd == "rg" else _GREP_VAL
    pattern, paths, opts, i, explicit = None, [], [], 1, False
    files_only = False
    globs = []
    while i < len(words):
        w = words[i]
        if w == "--":
            rest = words[i + 1:]
            if pattern is None and rest:
                pattern, rest = rest[0], rest[1:]
            paths += rest
            break
        if w.startswith("-") and len(w) > 1:
            opts.append(w)
            if w in ("--files", "-l", "--files-with-matches", "--files-without-match", "--count", "-c"):
                files_only = files_only or w == "--files"
            if w in ("-e", "--regexp") and i + 1 < len(words):
                pattern = words[i + 1]; explicit = True; i += 2; continue
            if w in vals and i + 1 < len(words):
                if w in ("-g", "--glob", "--iglob", "--include"):
                    globs.append(words[i + 1])
                elif w in ("-t", "--type"):
                    opts.append("--type=" + words[i + 1])
                i += 2; continue
            i += 1; continue
        if pattern is None:
            pattern = w
        else:
            paths.append(w)
        i += 1
    if files_only or pattern is None:
        return None
    if piped and not paths:
        return None   # filtering another command's output
    if not symbolish(pattern):
        return None
    if not code_target(paths, opts, globs):
        return None
    return pattern
