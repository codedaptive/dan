import os
import re
import shlex

from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.words.long_option import long_option
from dan.hooks.words.runner_line import runner_line
from dan.hooks.words.shell_lines import SHELL_LINES
from dan.hooks.words.skip_wrapper_options import skip_wrapper_options
from dan.hooks.words.xargs_feeds_children import xargs_feeds_children

_WRAPPERS = {"env", "nice", "time", "timeout", "gtimeout", "nohup", "caffeinate", "command", "builtin",
            "exec", "stdbuf", "chronic", "unbuffer", "noglob", "nocorrect", "!"}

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
_TEXT_RUNNERS = ("flock", "script", "watch")


def _reparsed(base, words, line):
    if base in SHELL_LINES:
        return True
    return base in _TEXT_RUNNERS and line not in {shlex.join(words[k:]) for k in range(len(words) + 1)}


def _sudo_long(name):
    """The letter of sudo's long option `name`, given whole or as a unique prefix; "-" for any other. sudo reads long
    options with getopt_long, which takes a unique prefix (--ed is --edit); an ambiguous one (--logi: --login or
    --login-class) makes sudo refuse to run and reads as no option."""
    return _SUDO_LONG.get(long_option(name, _SUDO_LONG_ALL), "-")


def _sudo_cwd(seen, letter, val, envs, start):
    if "i" in seen:
        start = envs[" cwd"] = "$HOME"
    if letter == "R":
        start = envs[" cwd"] = "$CHROOT"
    if letter == "D" and val and "$" not in start:
        envs[" cwd"] = val if val.startswith("~") else os.path.join(start, val)
    return start


def _skip_su_options(base, words, i, envs):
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
        else:
            k = next((k for k, c in enumerate(opt[1:], 1) if c in takes), len(opt))
            flags, letter, val = opt[1:k], opt[k:k + 1] or "-", opt[k + 1:] or None
        if val is not None:
            val = glued_tilde(val)
        elif letter in takes and i < len(words):
            val = words[i]
            i += 1
        shell = shell or any(c in _SHELL[su] for c in flags + letter)
        if su == "sudo":
            edit = edit or "e" in flags + letter
            start = _sudo_cwd(flags + letter, letter, val, envs, start)
    return i, shell, edit


def _su_command(base, words, i, envs):
    """sudo, sudoedit or doas (`base`) with its options from words[i]: the index after them, and what strip_prefix
    returns as the command when they end the prefix: the files to edit after "sudoedit --" (sudoedit, sudo -e), or []
    when -s/-i hands the rest to a shell; None when the prefix goes on."""
    i, shell, edit = _skip_su_options(base, words, i, envs)
    if edit:
        return i, ["sudoedit", "--", *words[i:]]
    if not shell:
        return i, None
    envs[" split"] = shlex.join(words[i:])
    envs[" reparsed"] = "1"
    if " ".join(words[i:]) != envs[" split"]:
        envs[" shell"] = " ".join(words[i:])
    return i, []


def strip_prefix(words):
    """Drop VAR=val assignments and wrappers (env, timeout 600, caffeinate -i, sudo -u bob, doas, builtin, ...).
    sudo -e and sudoedit return their files after "sudoedit --", which the guard judges as writes; the `--` keeps a file
    starting with `-` from being read as an option when the words are read again. A wrapper's options are skipped
    as skip_wrapper_options reads them; an option its table does not name goes under " unknown option" (check_tool
    refuses it in a lane session), and the words after the options are still returned as the command, so every
    check and the hooks that read them (the harness guard, runs_push) still see it. The runners
    runner_line reads (xargs, find -exec and the rest of a find, arch, flock, watch, ionice, taskset, dash and the
    other shells, su, setsid, script, xcrun, ...) put the line they run under " split" and return no words, so a `cd` in it moves nothing outside that line; one that runs no
    command puts an empty line there. Not after an env -S line, whose words after it are that line's arguments.
    Limits: python -c, perl -e and node -e code is not read as shell. On a lane, check_interpreter_writes
    judges quoted path literals as writes when the program shows a write. It does not judge paths built from
    pieces, here-doc programs, osascript, vi -c, gdb -ex or the contents of script files (sh do.sh, source x, . x, make -f,
    awk -f, --file, -E, --exec, -W file=, -W exec=); awk's words are read by awk_program,
    which refuses its code loads (-i, -l, @load). What such a call writes in the lane's Wuji request folder is checked
    after it runs (zone_guard.shell_writes_check, run by zone-guard.py context for a walled lane and its subagents): a
    changed path outside the walls is undone, its copy kept first in the lane's ledger quarantine (a new file itself,
    then removed; a tracked file's patch, then restored to the request's base); a folder, a special file, a path
    changed before the call or one git cannot restore is left and named. A call that changed the request base or
    moved HEAD to a commit not holding the recorded HEAD is skipped: logged, nothing undone, not blocked."""
    envs, i = {}, 0
    while i < len(words):
        w = words[i]
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)(\[[^]]*\])?(\+?)=(.*)$", w, re.S)
        if m:
            name, element, append, value = m.groups()
            if append:
                value = envs.get(name, "") + value
            envs[name] = "$" + name if element else value
            i += 1
            continue
        base = os.path.basename(w)
        if base == "command" and i + 1 < len(words) and words[i + 1] in ("-v", "-V"):
            return envs, []
        if base in _SU:
            i, command = _su_command(base, words, i + 1, envs)
            if command is not None:
                return envs, command
            continue
        if base in _WRAPPERS:
            i = skip_wrapper_options(base, words, i + 1, envs)
            continue
        line = None if " split" in envs else runner_line(words[i:], envs)
        if line is not None:
            envs[" split"] = line
            if base == "xargs" and not xargs_feeds_children(words[i + 1:]):
                envs[" unfed"] = ""
            if _reparsed(base, words[i:], line):
                envs[" reparsed"] = "1"
            return envs, []
        break
    return envs, words[i:]
