from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.without_c_folders import without_c_folders


def read_config(ctx, folder, args, envs, extra, query):
    """The finished `git config <query>` run as the git command `args` (the words after `git`) reads config:
    `git -C <folder> <its global options> <extra> config <query>`, its own -C pairs dropped (`folder` already places
    them), with `envs` (the command's VAR=value prefix) laid over the hook's environment. `extra` are the -c and
    --config-env options its alias expansions carried, which git applies too."""
    given = args[:git_globals(["git", *args], envs)[2] - 1]
    return ctx.ports.git.query_config(str(folder), (*without_c_folders(given), *extra), tuple(query),
                                      {**ctx.env, **envs})
