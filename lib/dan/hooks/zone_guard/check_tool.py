import os

from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.check_build_tool import check_build_tool
from dan.hooks.zone_guard.check_ccwuji import check_ccwuji
from dan.hooks.zone_guard.check_command_word import check_command_word
from dan.hooks.zone_guard.check_copy import check_copy
from dan.hooks.zone_guard.check_dir_helper import check_dir_helper
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.check_make import check_make
from dan.hooks.zone_guard.moot_test_command import check_moot_test
from dan.hooks.zone_guard.check_patch import check_patch
from dan.hooks.zone_guard.check_sed_perl import check_sed_perl
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.config import DIR_HELPERS, GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.inner_git import inner_git
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.walls import walls


def _check_wrapper_option(ctx, envs):
    """In a lane session, refuses a wrapper option its table does not name (skip_wrapper_options' " unknown option"):
    the guard cannot tell whether it takes a value, so what runs is unknown. The orchestrator session is not judged."""
    option = envs.get(" unknown option")
    if option is not None and lane_session(ctx):
        deny(GIT_ROUTE + f"the wrapper option `{option}` is one the guard does not know, so it cannot tell whether "
             "the option takes a value, and what runs is unknown; drop the option")


def _recursive(args):
    for word in args:
        if word == "--":
            break
        if word.startswith("--r"):
            return True
        if word.startswith("-") and not word.startswith("--") and ("r" in word or "R" in word):
            return True
    return False


def check_tool(ctx, cmd, words, cwd, envs, stdin=None, process=False):
    """Every check but the package managers' on one command `words` (its basename `cmd`), run from `cwd` under its
    own VAR= prefix `envs`: make, build, test runner, writes, patch, git (git apply's diff targets, then the rest of
    git) and ccwuji (check_ccwuji). `stdin` and `process` are what patch and git apply read: the segment's stdin as stdin_file gives it,
    and whether a process substitution stands in the segment. In a lane session a wrapper option the guard does not
    know is refused first (_check_wrapper_option), then a command word the shell rewrites (check_command_word), then
    the git commands another command's arguments may run (inner_git)."""
    _check_wrapper_option(ctx, envs)
    check_command_word(ctx, words[0])
    inner_git(ctx, cmd, words, cwd, envs)
    args = words[1:]
    if (ctx.ORC_ZONE or walls(ctx) or orc_only(ctx)) and (cmd in ("make", "gmake", "cargo", "swift", "xcodebuild", "moot-test", *DIR_HELPERS)
                                                or words[0].endswith("/moot-test") or cmd.startswith("python")):
        pass        # the orchestrator and a whole-repo lane run and build anything; only their writes and package managers are checked (walled: another lane's folders, orc_only: orchestrator_owns, ORC_ZONE: code package folders)
    elif cmd in ("make", "gmake"):
        check_make(ctx, args, cwd, envs)
    elif cmd in ("cargo", "swift", "xcodebuild"):
        check_build_tool(ctx, words, cwd)
    elif cmd == "moot-test" or words[0].endswith("/moot-test"):
        check_moot_test(ctx, words, cwd)
    elif cmd in DIR_HELPERS or (cmd.startswith("python") and any(os.path.basename(a) in DIR_HELPERS for a in args)):
        check_dir_helper(ctx, words, cwd)
    elif cmd == "tee":
        for a in path_args(args):
            check_write(ctx, a, cwd, "writing")
    elif cmd in ("sed", "gsed", "perl"):
        check_sed_perl(ctx, cmd, args, cwd)
    elif cmd in ("cp", "mv", "rsync", "install", "ln", "ditto", "link"):
        check_copy(ctx, cmd, args, cwd)
    elif cmd in ("rm", "rmdir", "touch", "truncate", "unlink", "sudoedit"):
        itself = cmd == "unlink" or (cmd == "rm" and not _recursive(args))
        for a in path_args(args):
            check_write(ctx, a, cwd, cmd, destructive=cmd in ("rm", "rmdir", "unlink"), link_itself=itself)
    elif cmd == "patch":
        check_patch(ctx, args, cwd, stdin, process)
    elif cmd == "git":
        check_git_apply(ctx, args, cwd, stdin, process)
        check_git(ctx, args, cwd, envs)
    elif cmd == "ccwuji":
        check_ccwuji(ctx, args, cwd, active(ctx) or walls(ctx))
