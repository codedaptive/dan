"""_run: one jj or git command with the team's config and codeteam's errors, and its _jj and _git forms, for codeteam_jj._run."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _run(command, args, cwd, config, run, *, config_home=False):
    config = host.Path(config)
    if not config.is_file():
        raise host.JjError(f"no jj config at {config}")
    # jj settings live only in the team's config file, which JJ_CONFIG points to;
    # `jj config set` writes under ~/.config/jj, so no call uses it (R-27, docs/RULINGS.md).
    # JJ_CONFIG does not cover the per-repository config jj writes, for a repository that has one, on every
    # command in it, so with
    # config_home the environment comes from jj_env, which also points XDG_CONFIG_HOME at CONFIG_HOME beside the
    # config (S-6, team/settled.md).
    env = host.jj_env(config, host.os.environ, host.CONFIG_HOME) if config_home else {**host.os.environ, "JJ_CONFIG": str(config)}
    try:
        result = (run or host.subprocess.run)([*command, *args], cwd=str(cwd), env=env,
                                              capture_output=True, text=True, stdin=host.subprocess.DEVNULL)
    except FileNotFoundError as error:
        # subprocess raises the same error for a missing cwd as for a missing program.
        if not host.Path(cwd).is_dir():
            raise host.JjError(f"no folder at {cwd}") from error
        raise host.JjError(f"{command[0]} not found") from error
    if result.returncode:
        raise host.JjError(f"{host.Path(command[0]).name} {' '.join(args[:2])} exited {result.returncode}: "
                           f"{result.stderr.strip()}")
    return result


def _jj(args, cwd, config, run):
    """Run one jj command; every jj call in this module goes through here."""
    return _run((host.JJ, *host.NO_EDITOR), args, cwd, config, run, config_home=True)


def _git(args, cwd, config, run):
    """Run one git command with JJ_CONFIG set and the same errors as a jj command; XDG_CONFIG_HOME passes through."""
    return _run((host.GIT,), args, cwd, config, run)
