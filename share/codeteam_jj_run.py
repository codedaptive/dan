"""_run: one jj or git command with codeteam's errors, for codeteam_jj._run."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _run(command, args, cwd, config=None, run=None):
    """Run command with args in cwd under a copy of the caller's environment; config is accepted and not read.
    JjError when the program or cwd is missing, or the command exits non-zero."""
    try:
        result = (run or host.subprocess.run)([*command, *args], cwd=str(cwd), env=dict(host.os.environ),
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
