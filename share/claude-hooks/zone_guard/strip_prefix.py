import os
import re

_WRAPPERS = {"env", "nice", "time", "timeout", "gtimeout", "nohup", "caffeinate", "command",
            "exec", "stdbuf", "chronic", "unbuffer"}


def strip_prefix(words):
    """Drop VAR=val assignments and wrappers (env, timeout 600, caffeinate -i, ...)."""
    envs, i = {}, 0
    while i < len(words):
        w = words[i]
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", w)
        if m:
            envs[m.group(1)] = m.group(2)
            i += 1
            continue
        base = os.path.basename(w)
        if base == "command" and i + 1 < len(words) and words[i + 1] in ("-v", "-V"):
            return envs, []
        if base in _WRAPPERS:
            i += 1
            while i < len(words) and words[i].startswith("-"):
                opt = words[i]
                i += 1
                if base == "env":
                    # env's options that take a value. -C/--chdir moves the folder the
                    # command runs in, -S/--split-string carries a command line; both go
                    # back to _check_segment under keys no shell variable can have.
                    key = {"-C": " cwd", "--chdir": " cwd", "-S": " split", "--split-string": " split"}
                    name, eq, val = opt.partition("=")
                    if eq and name in key:
                        envs[key[name]] = val
                    elif opt in key and i < len(words):
                        envs[key[opt]] = words[i]; i += 1
                    elif opt in ("-u", "--unset", "-P") and i < len(words):
                        i += 1
                    continue
                if base in ("nice", "timeout", "gtimeout") and opt in ("-n", "-s", "-k") and i < len(words):
                    i += 1
            if base in ("timeout", "gtimeout") and i < len(words) and re.fullmatch(r"[0-9.]+[smhd]?", words[i]):
                i += 1
            continue
        break
    return envs, words[i:]
