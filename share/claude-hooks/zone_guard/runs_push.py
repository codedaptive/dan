import os
import re
import shlex

from zone_guard.segments import segments
from zone_guard.split_redirects import split_redirects
from zone_guard.strip_keywords import strip_keywords
from zone_guard.strip_prefix import strip_prefix
from zone_guard.tokens import tokens


def _git_subcommand(args):
    """The git subcommand in args, after git's global options. Skips the same options check_git's loop
    does (-C, -c, --git-dir, --work-tree and their =value forms, --namespace, --exec-path,
    --config-env, --attr-source) but only to find the subcommand; it checks nothing."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a in ("-C", "--git-dir", "--work-tree", "-c") and i + 1 < len(args):
            i += 2; continue
        if a in ("--namespace", "--exec-path", "--config-env", "--attr-source"):
            i += 2; continue
        i += 1
    return args[i] if i < len(args) else None


def runs_push(cmd):
    """True when the command runs a push (git push, codeteam/codeteam2 push-up) or a ledger close
    (zone-tool ledger close). A push counts only when a command runs one: naming push-up in text,
    quotes, heredocs, -m messages or say lines does not (5 false stops, REQUEST #939). Each command
    segment is looked at after redirects, its leading shell keywords (strip_keywords: then, do,
    time, ...), VAR= and wrappers (env, timeout, ...) are dropped. It unwraps `env -S`, sudo -s and
    -i, doas -s, the runners strip_prefix reads (xargs, find -exec, arch, flock, watch, ionice, taskset, dash, fish, su -c, setsid,
    script, chrt, numactl, strace, ltrace, xcrun, sandbox-exec), python
    running a script, bash/sh/zsh -c and eval. Returns False when the command cannot be tokenised."""
    try:
        toks = tokens(cmd)
    except ValueError:
        return False
    for seg in segments(toks):
        words, _ = split_redirects(seg)
        envs, words = strip_prefix(strip_keywords(words))
        lines = (envs.get(" split"), envs.get(" shell"))   # env -S's line; sudo/doas -s and sudo -i's escaped and raw lines
        if any(runs_push(" ".join([line, *map(shlex.quote, words)])) for line in lines if line is not None):
            return True
        if not words:
            continue
        name, args = os.path.basename(words[0]), words[1:]
        if name.startswith("python"):
            script = next((j for j, a in enumerate(args) if not a.startswith("-")), None)
            if script is None:
                continue
            name, args = os.path.basename(args[script]), args[script + 1:]
        if name in ("bash", "sh", "zsh"):
            for j, a in enumerate(args):
                if re.fullmatch(r"-[a-z]*c[a-z]*", a) and j + 1 < len(args):
                    if runs_push(args[j + 1]):
                        return True
                    break
            continue
        if name == "eval":
            if runs_push(" ".join(args)):
                return True
            continue
        if name == "git" and _git_subcommand(args) == "push":
            return True
        if name in ("codeteam", "codeteam2") and next((a for a in args if not a.startswith("-")), None) == "push-up":
            return True
        if name == "zone-tool" and args[:2] == ["ledger", "close"]:
            return True
    return False
