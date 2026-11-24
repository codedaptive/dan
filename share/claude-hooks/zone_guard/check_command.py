import os
import re
import shlex

from zone_guard.active import active
from zone_guard.check_disk_space import check_disk_space
from zone_guard.check_package_manager import check_package_manager
from zone_guard.check_test_route import check_test_route
from zone_guard.check_tool import check_tool
from zone_guard.check_write import check_write
from zone_guard.config import HOME, PACKAGE_MANAGERS, SWT
from zone_guard.deny import deny
from zone_guard.judge_segments import judge_segments
from zone_guard.log import log
from zone_guard.resolve import resolve
from zone_guard.split_redirects import split_redirects
from zone_guard.stdin_file import stdin_file
from zone_guard.strip_prefix import strip_prefix
from zone_guard.substitutions import substitutions
from zone_guard.tokens import tokens
from zone_guard.trailing_comment import trailing_comment


def _shell_vars(envs):
    """envs without strip_prefix's folder and command-line keys (" cwd", " split", " shell": env -C and -S, sudo -D,
    -s and -i): the VAR=value pairs a command it runs inherits."""
    return {k: v for k, v in envs.items() if not k.startswith(" ")}


def _check_segment(seg, cwd, packages_only, outer, stdin=None, process=False):
    # what patch and git apply read, seen only in the raw segment and so passed to the command it runs (env -C,
    # sudo -D, bash -c, eval, env -S, sudo -s): the file stdin opens, and a process substitution, whose `)` the
    # segmenter splits at, hiding their operands (check_patch, check_git_apply)
    stdin, process = stdin_file(seg, cwd, stdin), process or any(re.fullmatch(r"[<>]\(", t) for t in seg)
    words, redirs = split_redirects(seg)
    if not packages_only:
        for r in redirs:
            check_write(r, cwd, "writing")
    own, words = strip_prefix(words)
    # outer: the VAR= of the segment that runs this one (bash -c, eval, env -C, env -S, sudo); it reaches only the
    # package managers, while every other check gets this segment's own prefix.
    envs = {**outer, **own}
    if " split" in envs:   # env -S 'cmd args' [more args], sudo/doas -s, sudo -i: check the command it runs
        d = envs.get(" cwd")   # holding `$` (sudo -i, -R): a folder the guard cannot know
        here = None if d and "$" in d else d and resolve(d, cwd or SWT) or cwd
        for line in (envs[" split"], envs.get(" shell")):   # " shell": the raw line of sudo/doas -s, sudo -i, when it differs
            if line is not None:
                check_command(" ".join([line, *map(shlex.quote, words)]), here, packages_only, _shell_vars(envs), stdin, process)
        return cwd
    if not words:
        return cwd
    if " cwd" in envs:     # env -C DIR cmd, sudo -D DIR cmd: cmd runs in DIR; the shell's own folder is unchanged
        here = None if "$" in envs[" cwd"] else resolve(envs[" cwd"], cwd or SWT)
        _check_segment(words, here, packages_only, _shell_vars(envs), stdin, process)
        return cwd
    cmd = os.path.basename(words[0])
    check_disk_space(cmd)
    args = words[1:]
    if cmd in ("cd", "pushd"):
        dirs = [a for a in args if not a.startswith("-")]
        if len(dirs) > 1:
            return None   # bash refuses a cd of several dirs and zsh reads it as a substitution: the folder is unknown
        tgt = dirs[0] if dirs else str(HOME)
        if "$" in tgt or "`" in tgt or (cwd is None and not os.path.isabs(tgt)):
            return None
        return resolve(tgt, cwd)
    if cmd in ("bash", "sh", "zsh"):
        for j, a in enumerate(args):
            if re.fullmatch(r"-[a-z]*c[a-z]*", a) and j + 1 < len(args):
                check_command(args[j + 1], cwd, packages_only, _shell_vars(envs), stdin, process)
                break
        return cwd
    if active() and not packages_only:
        check_test_route(words)
    if cmd in PACKAGE_MANAGERS:
        check_package_manager(words, cwd, envs)
    elif cmd == "eval":
        check_command(" ".join(args), cwd, packages_only, _shell_vars(envs), stdin, process)
    elif not packages_only:
        check_tool(cmd, words, cwd, own, stdin, process)
    return cwd


def check_command(cmd, cwd, packages_only=False, envs=None, stdin=None, process=False):
    """Raises Denied for the first part of the shell command `cmd`, run from `cwd`, that the guard refuses. With
    packages_only (a session pretool otherwise leaves alone: mode_packages) only the package managers and du and df are
    judged, still followed through cd, pushd, bash/sh/zsh -c, env -C and -S, sudo/doas -s, sudo -i and -D, eval and
    the VAR= and wrapper prefix; without it every other command is judged by check_tool. envs is the VAR=value
    environment `cmd` inherits from the segment that runs it: it reaches only the package-manager check,
    under each segment's own prefix (which wins); the other checks see a segment's own prefix alone.
    stdin and process are what patch and git apply read from the segment that runs `cmd` (_check_segment);
    judge_segments gives each segment the stdins it may have and its other readings. The inner command of each
    command substitution (substitutions: backticks and `$( )`, double-quoted ones included) is judged as a line of its
    own under every folder and stdin a segment of `cmd` was judged under, and under `cwd` and `stdin`; that
    over-judges a substitution against the other segments' folders and stdins. After a folder the guard cannot know
    (cwd None, as after `cd $VAR`) a relative path is not read, as in check_write. A substitution the guard cannot
    read, or whose inner command tokens() cannot read, is refused outside packages_only and skipped under it. That
    includes an inner command holding a `$'...'` with an escaped quote, since tokens() has no `$'` support, while
    the same text at the top level fails open as below.

    A line tokens() cannot read is refused when it holds a `#` that may start a comment (trailing_comment), outside
    packages_only; otherwise its substitutions are judged under `cwd` and `stdin`, and the rest of the line fails
    open."""
    try:
        toks = tokens(cmd)
    except ValueError:
        if trailing_comment(cmd) and not packages_only:     # packages_only judges no writes, so nothing to refuse
            log("parse_refused_comment", cmd[:200].replace("\n", " "))
            deny("the guard could not read this command line because of its trailing `#` comment; drop the comment "
                 "or quote it")
        _judge_substitutions(cmd, [(cwd, stdin)], packages_only, envs, process)
        log("parse_fail_open", cmd[:200].replace("\n", " "))
        return
    judged = []

    def judge(seg, here, sin):
        judged.append((here, sin))
        return _check_segment(seg, here, packages_only, envs or {}, sin, process)

    judge_segments(toks, cwd, stdin, judge)
    _judge_substitutions(cmd, [*judged, (cwd, stdin)], packages_only, envs, process)


def _judge_substitutions(cmd, pairs, packages_only, envs, process=False):
    """Judges the inner command of each command substitution in `cmd` under each distinct (folder, stdin) of `pairs`.
    A line whose substitutions cannot be read (substitutions raises ValueError, or RecursionError on nesting too deep
    for its reader or for judging them, which would otherwise leave the hook as an error, and so fail open) is
    refused, or skipped under packages_only. So is an inner command tokens() cannot read, outside packages_only:
    judged as a line of its own, it would fail open."""
    try:
        inners = substitutions(cmd)
        for inner in inners if not packages_only else ():
            tokens(inner)
        for here, sin in dict.fromkeys(pairs):
            for inner in inners:
                check_command(inner, here, packages_only, envs, sin, process)
    except (ValueError, RecursionError) as e:
        log("substitution_unread", f"{e}: {cmd[:200]}".replace("\n", " "))
        if packages_only:
            return
        deny(f"the guard could not read a command substitution on this line ({e}); close it, or run its command on "
             "a line of its own")
