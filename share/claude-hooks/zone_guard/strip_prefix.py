import os
import re
import shlex

from zone_guard.long_option import long_option

_WRAPPERS = {"env", "nice", "time", "timeout", "gtimeout", "nohup", "caffeinate", "command",
            "exec", "stdbuf", "chronic", "unbuffer", "noglob", "nocorrect", "!"}
# zsh's precommand modifiers noglob and nocorrect, and the shell's `!` that negates a pipeline's status, take no
# options, so a `-` word after one is never dropped as its option.
_BARE = {"noglob", "nocorrect", "!"}
# env's short options that take a value (-C dir, -S line, -u name, -P path), attached (-Cdir) or as the next word, and
# the long ones env reads the same way.
_ENV_VALUED = "CSuP"
_ENV_LONG = {"--chdir": "-C", "--split-string": "-S", "--unset": "-u"}
# The options of nice and timeout that take the next word as their value.
_WRAPPER_VALUED = {base: {"-n", "-s", "-k", "--adjustment"} for base in ("nice", "timeout", "gtimeout")}

# sudo's options that take a value, from its man page source (/usr/share/man/man8/sudo.8, whose BSD-auth sections
# -a/--auth-type and -c/--login-class the rendered page hides; -r and -t are Linux's), and doas's (its OpenBSD manual:
# doas is not installed on this machine). Every other short option takes none; so does every other long one,
# --preserve-env=list carrying its value after the `=`. sudoedit takes sudo's options; it, sudo -e and --edit make the
# words after them files to edit.
_SU = {"sudo": "sudo", "sudoedit": "sudo", "doas": "doas"}
_TAKES_VALUE = {"sudo": "acCDghpRUTurt", "doas": "uaC"}
_SUDO_LONG = {"--auth-type": "a", "--login-class": "c", "--close-from": "C", "--chdir": "D", "--group": "g",
              "--host": "h", "--prompt": "p", "--chroot": "R", "--other-user": "U", "--command-timeout": "T",
              "--user": "u", "--role": "r", "--type": "t", "--shell": "s", "--login": "i", "--edit": "e"}
# Every long option sudo.8 lists, which _sudo_long resolves a prefix against.
_SUDO_LONG_ALL = (*_SUDO_LONG, "--askpass", "--background", "--bell", "--help", "--list", "--no-update",
                  "--non-interactive", "--preserve-env", "--preserve-groups", "--remove-timestamp",
                  "--reset-timestamp", "--set-home", "--stdin", "--validate", "--version")
_SHELL = {"sudo": "si", "doas": "s"}


def _sudo_long(name):
    """The letter of sudo's long option `name`, given whole or as a unique prefix; "-" for any other. sudo reads long
    options with getopt_long, which takes a unique prefix (--ed is --edit); an ambiguous one (--logi: --login or
    --login-class) makes sudo refuse to run and reads as no option."""
    return _SUDO_LONG.get(long_option(name, _SUDO_LONG_ALL), "-")


def _chdir(envs, new):
    """env -C: the command's folder under " cwd". Each env starts its command at once, so a relative one is taken
    from an earlier one in the same prefix (env -C /a env -C ../b runs in /b); an absolute one replaces it; one
    holding `$` is never replaced."""
    prev = envs.get(" cwd", "")
    if "$" not in prev:
        envs[" cwd"] = os.path.join(prev, new)


def _sudo_cwd(seen, letter, val, envs, start):
    """sudo -D/--chdir DIR puts join(start, DIR) under " cwd", start being the folder this sudo began in. The last -D
    is the one judged, a relative one taken from start, never from an earlier -D; sudo 1.9.17 refuses a repeated -D
    with a usage error, so judging the last one can only over-refuse. -i (the login shell starts in $HOME) and -R/--chroot put a
    value holding `$` there instead, a folder the guard cannot know; it is returned as the new start, so no later -D
    replaces it, nor any -D when start already holds `$`."""
    if "i" in seen:
        start = envs[" cwd"] = "$HOME"
    if letter == "R":
        start = envs[" cwd"] = "$CHROOT"
    if letter == "D" and val and "$" not in start:
        envs[" cwd"] = os.path.join(start, val)
    return start


def _env_option(opt, words, i, envs):
    """One env option from words[i - 1]; returns the index after its value. -C/--chdir moves the folder the command
    runs in, -S/--split-string carries a command line; both go back to _check_segment under keys no shell variable
    can have. A short option's value is the rest of its word (-Cdir, -iSline, -uNAME), a long one's what follows its
    `=`; without one it is the next word."""
    if opt.startswith("--"):
        long, eq, val = opt.partition("=")
        name = _ENV_LONG.get(long)
    else:       # a cluster: flags up to the first letter that takes a value
        k = next((k for k, c in enumerate(opt[1:], 1) if c in _ENV_VALUED), len(opt))
        name, val = "-" + opt[k:k + 1] if k < len(opt) else None, opt[k + 1:]
        eq = val
    if name is None:
        return i
    if not eq:
        if i >= len(words):
            return i
        val, i = words[i], i + 1
    if name == "-C":
        _chdir(envs, val)
    elif name == "-S":
        envs[" split"] = val
    return i


def _skip_su_options(base, words, i, envs):
    """Skips sudo's, sudoedit's or doas's options from words[i], `--` included; returns the index of the command,
    whether -s/-i hands it to a shell and whether the words after are files to edit (sudoedit, sudo -e/--edit). A
    value is taken attached (-ubob, --user=bob, -Eubob) or as the next word."""
    su = _SU[base]
    shell, edit, takes, start = False, base == "sudoedit", _TAKES_VALUE[su], envs.get(" cwd", "")
    while i < len(words) and words[i].startswith("-"):
        opt = words[i]
        i += 1
        if opt == "--":
            break
        if opt.startswith("--"):
            name, eq, val = opt.partition("=")
            flags, letter, val = "", _sudo_long(name) if su == "sudo" else "-", val if eq else None
        else:       # a cluster: letters up to the first that takes a value, whose value is the rest or the next word
            k = next((k for k, c in enumerate(opt[1:], 1) if c in takes), len(opt))
            flags, letter, val = opt[1:k], opt[k:k + 1] or "-", opt[k + 1:] or None
        if letter in takes and val is None and i < len(words):
            val = words[i]
            i += 1
        shell = shell or any(c in _SHELL[su] for c in flags + letter)
        if su == "sudo":
            edit = edit or "e" in flags + letter
            start = _sudo_cwd(flags + letter, letter, val, envs, start)
    return i, shell, edit


def strip_prefix(words):
    """Drop VAR=val assignments and wrappers (env, timeout 600, caffeinate -i, sudo -u bob, doas, ...). sudo -e and
    sudoedit return their files after "sudoedit --", which the guard judges as writes; the `--` keeps a file
    starting with `-` from being read as an option when the words are read again."""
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
        if base in _SU:
            i, shell, edit = _skip_su_options(base, words, i + 1, envs)
            if edit:
                return envs, ["sudoedit", "--", *words[i:]]
            if shell:
                # sudo -s/-i and doas -s run the words after the options as one shell -c line, which goes under
                # " split" as env -S's does. sudo escapes each word first, so shlex.join is the line it runs. The
                # raw join, each word read as shell text, goes under " shell" when it differs and is checked too:
                # `sudo -i 'npm i -g x'` runs a command named `npm i -g x`, which the raw line refuses as npm: a
                # deliberate over-refusal. Either line refusing refuses the command.
                envs[" split"] = shlex.join(words[i:])
                if " ".join(words[i:]) != envs[" split"]:
                    envs[" shell"] = " ".join(words[i:])
                return envs, []
            continue
        if base in _WRAPPERS:
            i = _skip_wrapper_options(base, words, i + 1, envs)
            continue
        break
    return envs, words[i:]


def _skip_wrapper_options(base, words, i, envs):
    """Skips the options of the wrapper `base` from words[i] (none for _BARE's), with the values nice and timeout
    take and timeout's duration; env's go through _env_option. Returns the index of the word after them."""
    while base not in _BARE and i < len(words) and words[i].startswith("-"):
        opt, i = words[i], i + 1
        if base == "env":
            i = _env_option(opt, words, i, envs)
        elif opt in _WRAPPER_VALUED.get(base, ()) and i < len(words):
            i += 1
    if base in ("timeout", "gtimeout") and i < len(words) and re.fullmatch(r"[0-9.]+[smhd]?", words[i]):
        i += 1
    return i
