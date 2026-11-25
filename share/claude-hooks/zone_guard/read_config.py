import os
import subprocess

from git_globals import git_globals


def read_config(folder, args, envs, extra, query):
    """The finished `git config <query>` run as the git command `args` (the words after `git`) reads config:
    `git -C <folder> <its global options> <extra> config <query>`, its own -C pairs dropped (`folder` already places
    them), with `envs` (the command's VAR=value prefix) laid over the hook's environment. `extra` are the -c and
    --config-env options its alias expansions carried, which git applies too."""
    given = args[:git_globals(["git", *args], envs)[2] - 1]
    kept = [w for k, w in enumerate(given) if w != "-C" and (k == 0 or given[k - 1] != "-C")]
    return subprocess.run(["git", "-C", str(folder), *kept, *extra, "config", *query],
                          capture_output=True, text=True, env={**os.environ, **envs})
