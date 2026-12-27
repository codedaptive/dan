import os

from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.check_build_tool import check_build_tool
from dan.hooks.zone_guard.check_ccwuji import check_ccwuji
from dan.hooks.zone_guard.check_command_word import check_command_word
from dan.hooks.zone_guard.check_copy import check_copy
from dan.hooks.zone_guard.check_dir_helper import check_dir_helper
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_make import check_make
from dan.hooks.zone_guard.moot_test_command import check_moot_test
from dan.hooks.zone_guard.check_patch import check_patch
from dan.hooks.zone_guard.check_sed_perl import check_sed_perl
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.config import DIR_HELPERS, GIT_ROUTE, PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.inner_git import inner_git
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.named_request_doc import named_request_doc
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.zone_guard.routed_git_apply import routed_git_apply
from dan.hooks.zone_guard.walls import walls


def _check_wrapper_option(ctx, envs):
    """In a lane session, refuses a wrapper option its table does not name (skip_wrapper_options' " unknown option"):
    the guard cannot tell whether it takes a value, so what runs is unknown. The orchestrator session is not judged."""
    option = envs.get(" unknown option")
    if option is not None and lane_session(ctx):
        deny(GIT_ROUTE + f"the wrapper option `{option}` is one the guard does not know, so it cannot tell whether "
             "the option takes a value, and what runs is unknown; drop the option")


def check_tool(ctx, cmd, words, cwd, envs, stdin=None, process=False):
    """Every check but the package managers' on one command `words` (its basename `cmd`), run from `cwd` under its
    own VAR= prefix `envs`: make, build, test runner, writes, patch, git (git apply's diff targets, then the rest of
    git) and ccwuji (check_ccwuji). Patch and git apply use `stdin` as stdin_file gives it. They and the sed
    script check use `process` to tell whether the segment contains a process substitution. In a lane session
    a wrapper option the guard does not know is refused first (_check_wrapper_option), then a command word the
    shell rewrites (check_command_word), then the git commands another command's arguments may run (inner_git)."""
    _check_wrapper_option(ctx, envs)
    check_command_word(ctx, words[0], words[1:], stdin=stdin)
    if reason := named_request_doc(ctx, cmd, words[1:], cwd, stdin, process):
        deny(PKG_ROUTE + reason)
    inner_git(ctx, cmd, words, cwd, envs, stdin=stdin)
    args = words[1:]
    if (ctx.ORC_ZONE or walls(ctx) or orc_only(ctx)) and (cmd in ("make", "gmake", "cargo", "swift", "xcodebuild", "moot-test", *DIR_HELPERS)
                                                or words[0].endswith("/moot-test") or cmd.startswith("python")):
        pass
    elif cmd in ("make", "gmake"):
        check_make(ctx, args, cwd, envs)
    elif cmd in ("cargo", "swift", "xcodebuild"):
        check_build_tool(ctx, words, cwd, envs)
    elif cmd == "moot-test" or words[0].endswith("/moot-test"):
        check_moot_test(ctx, words, cwd)
    elif cmd in DIR_HELPERS or (cmd.startswith("python") and any(os.path.basename(a) in DIR_HELPERS for a in args)):
        check_dir_helper(ctx, words, cwd)
    elif cmd == "tee":
        for a in path_args(args):
            refuse_global_gitconfig(ctx, a, cwd, "writing")
            check_write(ctx, a, cwd, "writing")
    elif cmd in ("sed", "gsed", "perl"):
        check_sed_perl(ctx, cmd, args, cwd)
    elif cmd in ("cp", "mv", "rsync", "install", "ln", "ditto", "link"):
        check_copy(ctx, cmd, args, cwd)
    elif cmd in ("rm", "rmdir", "touch", "truncate", "unlink", "sudoedit"):
        for a in path_args(args):
            check_write(ctx, a, cwd, cmd, destructive=cmd in ("rm", "rmdir", "unlink"))
    elif cmd == "patch":
        check_patch(ctx, args, cwd, stdin, process)
    elif cmd == "git":
        routed_git_apply(ctx, args, cwd, stdin, process, envs)
        check_git(ctx, args, cwd, envs)
    elif cmd == "ccwuji":
        check_ccwuji(ctx, args, cwd, active(ctx) or walls(ctx))
