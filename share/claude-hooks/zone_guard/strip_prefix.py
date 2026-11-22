import os
import re

_WRAPPERS = {"env", "nice", "time", "timeout", "gtimeout", "nohup", "caffeinate", "command",
            "exec", "stdbuf", "chronic", "unbuffer"}

# sudo's options that take a value (man sudo; -r and -t are Linux's) and doas's (its OpenBSD manual: doas is not
# installed on this machine). Every other short option takes none; so does every other long one, --preserve-env=list
# carrying its value after the `=`.
_TAKES_VALUE = {"sudo": "CDghpRUTurt", "doas": "uaC"}
_SUDO_LONG = {"--close-from": "C", "--chdir": "D", "--group": "g", "--host": "h", "--prompt": "p", "--chroot": "R",
              "--other-user": "U", "--command-timeout": "T", "--user": "u", "--role": "r", "--type": "t",
              "--shell": "s", "--login": "i"}
_SHELL = {"sudo": "si", "doas": "s"}


def _sudo_cwd(seen, letter, val, envs):
    """sudo -D/--chdir DIR goes under " cwd" as env -C does; -i (the login shell starts in $HOME) and -R/--chroot put
    a value holding `$` there instead, a folder the guard cannot know, which a later -D does not replace."""
    if "i" in seen:
        envs[" cwd"] = "$HOME"
    if letter == "R":
        envs[" cwd"] = "$CHROOT"
    if letter == "D" and val and "$" not in envs.get(" cwd", ""):
        envs[" cwd"] = val


def _skip_su_options(base, words, i, envs):
    """Skips sudo's or doas's options from words[i], `--` included; returns the index of the command and whether
    -s/-i hands it to a shell. A value is taken attached (-ubob, --user=bob, -Eubob) or as the next word."""
    shell, takes = False, _TAKES_VALUE[base]
    while i < len(words) and words[i].startswith("-"):
        opt = words[i]
        i += 1
        if opt == "--":
            break
        if opt.startswith("--"):
            name, eq, val = opt.partition("=")
            flags, letter, val = "", _SUDO_LONG.get(name, "-") if base == "sudo" else "-", val if eq else None
        else:       # a cluster: letters up to the first that takes a value, whose value is the rest or the next word
            k = next((k for k, c in enumerate(opt[1:], 1) if c in takes), len(opt))
            flags, letter, val = opt[1:k], opt[k:k + 1] or "-", opt[k + 1:] or None
        if letter in takes and val is None and i < len(words):
            val = words[i]
            i += 1
        shell = shell or any(c in _SHELL[base] for c in flags + letter)
        if base == "sudo":
            _sudo_cwd(flags + letter, letter, val, envs)
    return i, shell


def strip_prefix(words):
    """Drop VAR=val assignments and wrappers (env, timeout 600, caffeinate -i, sudo -u bob, doas, ...)."""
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
        if base in _TAKES_VALUE:
            i, shell = _skip_su_options(base, words, i + 1, envs)
            if shell:
                # sudo -s/-i and doas -s run the words after the options as one shell -c string, under " split" as
                # env -S's. Joined raw: sudo escapes each word, so a quoted word is checked split at its spaces
                # here, which can only refuse more than sudo would run, never less.
                envs[" split"] = " ".join(words[i:])
                return envs, []
            continue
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
                if base in ("nice", "timeout", "gtimeout") and opt in ("-n", "-s", "-k", "--adjustment") and i < len(words):
                    i += 1
            if base in ("timeout", "gtimeout") and i < len(words) and re.fullmatch(r"[0-9.]+[smhd]?", words[i]):
                i += 1
            continue
        break
    return envs, words[i:]
