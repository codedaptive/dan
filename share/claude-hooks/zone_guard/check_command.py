import os
import re
import shlex

from zone_guard.active import active
from zone_guard.check_build_tool import check_build_tool
from zone_guard.check_dir_helper import check_dir_helper
from zone_guard.check_git import check_git
from zone_guard.check_jj import check_jj
from zone_guard.check_make import check_make
from zone_guard.check_moot_test import check_moot_test
from zone_guard.check_sed_perl import check_sed_perl
from zone_guard.check_test_route import check_test_route
from zone_guard.check_write import check_write
from zone_guard.check_package_manager import check_package_manager
from zone_guard.check_patch import check_patch
from zone_guard.config import DIR_HELPERS, HOME, ORC_ZONE, PACKAGE_MANAGERS, SWT
from zone_guard.holds_zone import holds_zone
from zone_guard.log import log
from zone_guard.orc_only import orc_only
from zone_guard.other_readings import other_readings
from zone_guard.path_args import path_args
from zone_guard.piped_segments import piped_segments
from zone_guard.resolve import resolve
from zone_guard.segments import segments
from zone_guard.split_redirects import split_redirects
from zone_guard.stdin_file import UNREAD, stdin_file
from zone_guard.strip_prefix import strip_prefix
from zone_guard.tokens import tokens
from zone_guard.walls import walls


def _shell_vars(envs):
    """envs without strip_prefix's folder and command-line keys (" cwd", " split", " shell": env -C and -S, sudo -D,
    -s and -i): the VAR=value pairs a command it runs inherits."""
    return {k: v for k, v in envs.items() if not k.startswith(" ")}


def _check_segment(seg, cwd, packages_only, outer, stdin=None, process=False):
    # what patch reads, seen only in the raw segment and so passed to the command it runs (env -C, sudo -D, bash -c,
    # eval, env -S, sudo -s): the file stdin opens, and
    # a process substitution, whose `)` the segmenter splits at, hiding patch's operands (check_patch)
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
    args = words[1:]
    if cmd in ("cd", "pushd"):
        tgt = next((a for a in args if not a.startswith("-")), str(HOME))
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
        _check_tool(cmd, words, cwd, own, stdin, process)
    return cwd


def _check_tool(cmd, words, cwd, envs, stdin=None, process=False):
    """Every check but the package managers' on one command: make, build, test runner, writes, git and jj."""
    args = words[1:]
    if (ORC_ZONE or walls() or orc_only()) and (cmd in ("make", "gmake", "cargo", "swift", "xcodebuild", "moot-test", *DIR_HELPERS)
                                                or words[0].endswith("/moot-test") or cmd.startswith("python")):
        pass        # the orchestrator and a whole-repo lane run and build anything; only their writes and package managers are checked (walled: another lane's folders, orc_only: orchestrator_owns, ORC_ZONE: code package folders)
    elif cmd in ("make", "gmake"):
        check_make(args, cwd, envs)
    elif cmd in ("cargo", "swift", "xcodebuild"):
        check_build_tool(words, cwd)
    elif cmd == "moot-test" or words[0].endswith("/moot-test"):
        check_moot_test(words, cwd)
    elif cmd in DIR_HELPERS or (cmd.startswith("python") and any(os.path.basename(a) in DIR_HELPERS for a in args)):
        check_dir_helper(words, cwd)
    elif cmd == "tee":
        for a in path_args(args):
            check_write(a, cwd, "writing")
    elif cmd in ("sed", "gsed", "perl"):
        check_sed_perl(cmd, args, cwd)
    elif cmd in ("cp", "mv", "rsync", "install", "ln", "ditto"):
        pa = path_args(args)
        if pa:
            dest = pa[-1]
            dp = resolve(dest, cwd) if (cwd or os.path.isabs(dest)) and "$" not in dest else None
            if dp and os.path.isdir(dp) and holds_zone(dp) and len(pa) > 1:
                for src in pa[:-1]:      # into a folder: judge each file where it lands
                    check_write(os.path.join(dp, os.path.basename(src)), cwd, f"{cmd} into")
            else:
                check_write(dest, cwd, f"{cmd} into")
        if cmd == "mv":
            for a in pa[:-1]:
                check_write(a, cwd, "mv from")
    elif cmd in ("rm", "rmdir", "touch", "truncate", "unlink", "sudoedit"):
        for a in path_args(args):   # sudoedit: strip_prefix gives it "--" and then only files
            check_write(a, cwd, cmd)
    elif cmd == "patch":
        check_patch(args, cwd, stdin, process)
    elif cmd == "git":
        check_git(args, cwd, envs)
    elif cmd == "jj" and (active() or walls()):
        check_jj(args, cwd)


def check_command(cmd, cwd, packages_only=False, envs=None, stdin=None, process=False):
    """Raises Denied for the first part of the shell command `cmd`, run from `cwd`, that the guard refuses. With
    packages_only (a session pretool otherwise leaves alone: mode_packages) only the package managers are judged,
    still followed through cd, pushd, bash/sh/zsh -c, env -C and -S, sudo/doas -s, sudo -i and -D, eval and the VAR= and wrapper
    prefix. envs is the VAR=value environment `cmd` inherits from the segment that runs it: it reaches only the package-manager check,
    under each segment's own prefix (which wins); the other checks see a segment's own prefix alone. stdin and
    process are what patch reads from the segment that runs `cmd` (_check_segment), stdin UNREAD for a segment a pipe
    feeds or may feed (piped_segments); each segment is also judged under its other_readings."""
    try:
        toks = tokens(cmd)
    except ValueError:
        log("parse_fail_open", cmd[:200].replace("\n", " "))
        return
    for seg, piped in zip(segments(toks), piped_segments(toks)):
        sin = UNREAD if piped else stdin
        for other in other_readings(seg):
            _check_segment(other, cwd, packages_only, envs or {}, sin, process)
        cwd = _check_segment(seg, cwd, packages_only, envs or {}, sin, process)
