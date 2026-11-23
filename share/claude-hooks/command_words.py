"""The words of one part of a shell command from the program it runs on; harness_guard/part_target.py and
part_folders.py use it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zone_guard.strip_prefix import strip_prefix


def command_words(words):
    """One part's words from the program it runs on, as (envs, words, cwd, lines), its VAR=value prefixes and wrappers
    (env, nohup, timeout 60, nice -n 5, sudo -u bob...) dropped by zone_guard's strip_prefix, the one wrapper list:
    `envs` the variables assigned in front of the program (env's included); `cwd` the folder an `env -C D` or
    `sudo -D D` runs it in, relative to the part's folder, its variables expanded from the hook's environment, so one
    still holding `$` is a folder the guard cannot know (an unset variable, sudo -R's chroot), or None when there is
    none; `lines` the command lines an `env -S LINE` splits into a command or `sudo -s`/`-i` hands to a shell
    (strip_prefix's " split" line, and its " shell" line, the words read raw, when that differs)."""
    found, rest = strip_prefix(words)
    envs = {key: value for key, value in found.items() if not key.startswith(" ")}
    cwd = found.get(" cwd")
    lines = [found[key] for key in (" split", " shell") if key in found]
    return envs, rest, None if cwd is None else os.path.expandvars(cwd), lines
