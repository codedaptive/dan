from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.line_home import line_home
from dan.hooks.zone_guard.without_c_folders import without_c_folders


def read_config(ctx, folder, args, envs, extra, query):
    given = args[:git_globals(["git", *args], envs)[2] - 1]
    env = dict(ctx.env)
    if (home := line_home(ctx)) is not None:
        env["HOME"] = home
    env.update(envs)
    return ctx.ports.git.query_config(str(folder), (*without_c_folders(given), *extra), tuple(query), env)
