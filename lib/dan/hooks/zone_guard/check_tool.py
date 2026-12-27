import os
from functools import partial
from itertools import repeat

from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.check_build_tool import check_build_tool
from dan.hooks.zone_guard.check_ccwuji import check_ccwuji
from dan.hooks.zone_guard.check_command_word import check_command_word
from dan.hooks.zone_guard.check_copy import check_copy
from dan.hooks.zone_guard.check_dir_helper import check_dir_helper
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_interpreter_writes import check_interpreter_writes
from dan.hooks.zone_guard.check_make import check_make
from dan.hooks.zone_guard.moot_test_command import check_moot_test
from dan.hooks.zone_guard.check_patch import check_patch
from dan.hooks.zone_guard.check_sed_perl import check_sed_perl
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.config import DIR_HELPERS, GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.inner_git import inner_git
from dan.hooks.zone_guard.judge_substitutions import judge_substitutions
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.program_text_index import program_text_index
from dan.hooks.zone_guard.refuse_named_doc import refuse_named_doc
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
    shell rewrites (check_command_word). Judge protected request documents before interpreter writes
    (check_interpreter_writes), then git commands another command's arguments may run (inner_git)."""
    _check_wrapper_option(ctx, envs)
    args = words[1:]
    check_command_word(ctx, words[0], args, stdin=stdin)
    refuse_named_doc(ctx, cmd, args, cwd, stdin, process)
    if lane_session(ctx) and not ctx.ORC_ZONE:
        check_interpreter_writes(ctx, cmd, words, cwd, partial(check_write, literal=True))
        if cmd == "perl" and (index := program_text_index(cmd, words)) is not None and "`" in words[index]:
            judge_substitutions(ctx, words[index], repeat([(cwd, stdin)]), False, envs, process)
    inner_git(ctx, cmd, words, cwd, envs, stdin=stdin)
    if (cmd in ("make", "gmake", "cargo", "swift", "xcodebuild", "moot-test", *DIR_HELPERS)
            or cmd.startswith("python") or words[0].endswith("/moot-test")):
        _build_command(ctx, cmd, words, cwd, envs)
        return
    _dispatch(ctx, cmd, args, cwd, envs, stdin, process)


def _build_command(ctx, cmd, words, cwd, envs):
    if ctx.ORC_ZONE or walls(ctx) or orc_only(ctx):
        return
    if cmd in ("make", "gmake"):
        check_make(ctx, words[1:], cwd, envs)
    elif cmd in ("cargo", "swift", "xcodebuild"):
        check_build_tool(ctx, words, cwd, envs)
    elif cmd == "moot-test" or words[0].endswith("/moot-test"):
        check_moot_test(ctx, words, cwd)
    elif cmd in DIR_HELPERS or any(os.path.basename(a) in DIR_HELPERS for a in words[1:]):
        check_dir_helper(ctx, words, cwd)


def _dispatch(ctx, cmd, args, cwd, envs, stdin, process):
    if cmd == "tee":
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
