from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.substitution_spans import substitution_spans
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.parallel_command import parallel_command
from dan.hooks.zone_guard.parallel_options import parallel_options
from dan.hooks.zone_guard.reparsed_config import reparsed_config
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def _rewritten_alone(line, session):
    """Whether `line` is one command whose program word the shell rewrites: the checks of parallel's own words
    (inner_git) judge what that word may run, stdin included, so their refusal is the one given."""
    commands, _ = argument_commands(line, session=session)
    return len(commands) == 1 and bool(commands[0][2]) and shell_rewrites(commands[0][2][0])


def judge_parallel(ctx, program: str, args: list[str], cwd: str | None, envs: dict[str, str],
                   packages_only: bool) -> None:
    i, opts = parallel_options(args, ctx.env, envs, program)
    lines = parallel_command(args, i, opts, packages_only)
    if lines is None:
        deny(f"{PKG_ROUTE}The guard cannot tell what `{program}` runs; run the command directly "
             f"or give `{program}` an explicit command and only options the guard recognizes.")
    _, inners = substitution_spans(" ".join(args))
    for line in lines:
        with reparsed_config(ctx, "" if line in inners or _rewritten_alone(line, ctx.env) else line):
            ctx.check_command(ctx, line, cwd, packages_only, envs)
