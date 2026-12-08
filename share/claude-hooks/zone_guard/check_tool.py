import os

from zone_guard.active import active
from zone_guard.check_build_tool import check_build_tool
from zone_guard.check_ccwuji import check_ccwuji
from zone_guard.check_command_word import check_command_word
from zone_guard.check_copy import check_copy
from zone_guard.check_dir_helper import check_dir_helper
from zone_guard.check_git import check_git
from zone_guard.check_git_apply import check_git_apply
from zone_guard.check_jj import check_jj
from zone_guard.check_make import check_make
from zone_guard.check_moot_test import check_moot_test
from zone_guard.check_patch import check_patch
from zone_guard.check_sed_perl import check_sed_perl
from zone_guard.check_write import check_write
from zone_guard.config import DIR_HELPERS, GIT_ROUTE, ORC_ZONE
from zone_guard.deny import deny
from zone_guard.inner_git import inner_git
from zone_guard.lane_session import lane_session
from zone_guard.orc_only import orc_only
from zone_guard.path_args import path_args
from zone_guard.walls import walls


def _check_wrapper_option(envs):
    """In a lane session, refuses a wrapper option its table does not name (skip_wrapper_options' " unknown option"):
    the guard cannot tell whether it takes a value, so what runs is unknown. The orchestrator session is not judged."""
    option = envs.get(" unknown option")
    if option is not None and lane_session():
        deny(GIT_ROUTE + f"the wrapper option `{option}` is one the guard does not know, so it cannot tell whether "
             "the option takes a value, and what runs is unknown; drop the option")


def check_tool(cmd, words, cwd, envs, stdin=None, process=False):
    """Every check but the package managers' on one command `words` (its basename `cmd`), run from `cwd` under its
    own VAR= prefix `envs`: make, build, test runner, writes, patch, git (git apply's diff targets, then the rest of
    git), jj and ccwuji (check_ccwuji). `stdin` and `process` are what patch and git apply read: the segment's stdin as stdin_file gives it,
    and whether a process substitution stands in the segment. In a lane session a wrapper option the guard does not
    know is refused first (_check_wrapper_option), then a command word the shell rewrites (check_command_word), then
    the git and jj commands another command's arguments may run (inner_git).
    jj's zone-bookmark check runs for every lane session; its folder checks for zoned and walled lanes only."""
    _check_wrapper_option(envs)
    check_command_word(words[0])
    inner_git(cmd, words, cwd, envs)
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
    elif cmd in ("cp", "mv", "rsync", "install", "ln", "ditto", "link"):
        check_copy(cmd, args, cwd)
    elif cmd in ("rm", "rmdir", "touch", "truncate", "unlink", "sudoedit"):
        for a in path_args(args):   # sudoedit: strip_prefix gives it "--" and then only files
            check_write(a, cwd, cmd)
    elif cmd == "patch":
        check_patch(args, cwd, stdin, process)
    elif cmd == "git":
        check_git_apply(args, cwd, stdin, process)
        check_git(args, cwd, envs)
    elif cmd == "jj":
        check_jj(args, cwd, active() or walls())
    elif cmd == "ccwuji":
        check_ccwuji(args, cwd, active() or walls())
