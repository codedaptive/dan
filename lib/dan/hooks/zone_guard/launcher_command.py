from dan.hooks.words.runner_command import RUNNER_COMMAND, runner_command
from dan.hooks.words.wrapper_options import wrapper_options

_UV_LONGS = {
    **dict.fromkeys((
        "--with", "--with-editable", "--with-requirements", "--directory", "--project", "--package", "--extra",
        "--group", "--no-group", "--only-group", "--env-file", "--index", "--default-index", "--extra-index-url",
        "--from", "--color", "--cache-dir", "--config-file", "--link-mode", "--python-preference", "--prerelease",
        "--resolution", "--exclude-newer", "--keyring-provider", "--refresh-package", "--reinstall-package",
        "--allow-insecure-host", "--no-binary-package", "--no-build-package",
    ), "#"),
    **dict.fromkeys((
        "--no-sync", "--frozen", "--locked", "--isolated", "--no-project", "--all-extras", "--no-dev", "--active",
        "--offline", "--exact", "--no-config", "--native-tls", "--no-progress", "--refresh", "--reinstall",
        "--no-env-file", "--all-packages", "--only-dev", "--no-editable", "--no-binary", "--no-build",
        "--no-build-isolation", "--compile-bytecode", "--managed-python", "--no-managed-python",
        "--no-python-downloads", "--script", "--gui-script",
    ), "!"),
    "--python": "p", "--index-url": "i", "--find-links": "f", "--upgrade-package": "P", "--config-setting": "C",
    "--quiet": "q", "--verbose": "v", "--no-cache": "n", "--help": "h", "--version": "V", "--upgrade": "U",
}
_POETRY_LONGS = {
    "--directory": "C", "--project": "P", "--quiet": "q", "--verbose": "v", "--no-interaction": "n", "--help": "h",
    "--version": "V", **dict.fromkeys(("--ansi", "--no-ansi", "--no-plugins", "--no-cache"), "!"),
}
_PIPENV_LONGS = {
    "--python": "#", "--verbose": "v", "--quiet": "q", "--help": "h",
    **dict.fromkeys(("--where", "--venv", "--py", "--envs", "--rm", "--bare", "--man", "--support",
                     "--site-packages", "--clear", "--version"), "!"),
}
_PDM_LONGS = {
    "--project": "p", "--config": "c", "--lockfile": "L", "--venv": "#", "--verbose": "v", "--quiet": "q",
    "--help": "h", "--version": "V", "--ignore-python": "I", "--global": "g", "--list": "l",
    "--site-packages": "s", "--json": "j", **dict.fromkeys(("--recreate", "--no-cache"), "!"),
}
_RUN_TABLES = {
    "uv": ("piPCf#", "", _UV_LONGS, "qvnhVU"),
    "poetry": ("CP", "", _POETRY_LONGS, "qvnhV"),
    "pipenv": ("#", "", _PIPENV_LONGS, "vqh"),
    "pdm": ("pcL#", "", _PDM_LONGS, "vqhVIglsj"),
}
_HATCH = ("ep#", "", {"--env": "e", "--project": "p", "--config": "#", "--data-dir": "#", "--cache-dir": "#",
                       "--verbose": "v", "--quiet": "q", "--help": "h", "--version": "V",
                       **dict.fromkeys(("--color", "--no-color", "--interactive", "--no-interactive"), "!")}, "vqh")
_NPX_LONGS = {
    "--package": "p", "--call": "c", "--yes": "y", "--no": "!", "--no-install": "!",
    "--quiet": "q", "--help": "h", "--version": "v", "--cache": "#", "--userconfig": "#",
    "--registry": "#", "--workspace": "w", "--prefix": "C",
    **dict.fromkeys(("--silent", "--prefer-offline", "--prefer-online", "--offline"), "!"),
}
_MISE_LONGS = {
    "--quiet": "q", "--verbose": "v", "--yes": "y", "--help": "h", "--version": "V",
    "--cd": "C", "--env": "E", "--jobs": "j", "--log-level": "#",
    **dict.fromkeys(("--no-config", "--raw", "--locked", "--silent", "--debug", "--trace"), "!"),
}
_INFO = frozenset(("--version", "--help"))


def _npx(args):
    i, opts = wrapper_options(args, 0, "pcwC#", longs=_NPX_LONGS)
    line = runner_command(args[i:], opts, list)
    if line == RUNNER_COMMAND:
        return "npx"
    if "c" in opts:
        return ["sh", "-c", opts["c"]]
    return line


def _mise(args):
    i, opts = wrapper_options(args, 0, "CEj#", longs=_MISE_LONGS)
    if None in opts:
        return "mise exec"
    if i == len(args) or args[i] not in ("exec", "x"):
        return None
    return args[args.index("--", i) + 1:] if "--" in args[i:] else None


def _run_words(cmd, args):
    """The command words cmd's `run` launches (runner_command), or `<cmd> run` when its table cannot read them."""
    table = _RUN_TABLES[cmd]
    i, opts = wrapper_options(args, 0, *table)
    if args[i:i + 1] != ["run"]:
        return f"{cmd} run" if None in opts else None
    j, run_opts = wrapper_options(args, i + 1, *table)
    line = runner_command(args[j:], {**opts, **run_opts}, list)
    return f"{cmd} run" if line == RUNNER_COMMAND else line


def _rustup(args):
    remaining = iter(args)
    for word in remaining:
        if word in ("-v", "--verbose", "-q", "--quiet"):
            continue
        if word != "run":
            return "rustup run" if word.startswith("-") else None
        toolchain = next(remaining, "")
        if toolchain == "--install":
            toolchain = next(remaining, "")
        return "rustup run" if toolchain.startswith("-") else list(remaining)
    return None


def _hatch(args):
    i, _ = wrapper_options(args, 0, *_HATCH)
    if args[i:i + 1] == ["test"]:
        return "hatch test"
    script = args[i + 1:i + 2]
    if args[i:i + 1] == ["run"] and script and (script[0] == "test" or script[0].startswith("test:")):
        return f"hatch run {script[0]}"
    return None


def launcher_command(cmd: str, args: list[str]) -> str | list[str] | None:
    """What the launcher cmd (a basename) runs with its arguments args. For uv, poetry, pipenv and pdm, whose global
    options and then run's options are read through wrapper_options with a table per tool: the command words after
    run's options (a list, empty when none); `<cmd> run` (a str, a test run to refuse) when an option the table does
    not name comes before the first operand or among run's options, or the command word starts with `-`
    (runner_command), since the guard cannot tell what runs; None when the first operand is not run. For npx, the
    command words after its options, or its -c line under sh -c; for mise, the words after the `--` of exec or x, None
    without one; `npx` or `mise exec` (a str, refused as uv's is) for an option the table does not name. For hatch
    `test`, hatch `run test` or `run test:<x>`, and tox or nox with any arguments but --version and --help alone, the
    label of the test run (a str). None when cmd is no launcher or launches nothing to judge."""
    if cmd in _RUN_TABLES:
        return _run_words(cmd, args)
    if cmd == "npx":
        return _npx(args)
    if cmd == "mise":
        return _mise(args)
    if cmd == "rustup":
        return _rustup(args)
    if cmd == "hatch":
        return _hatch(args)
    if cmd in ("tox", "nox") and not (args and set(args) <= _INFO):
        return cmd
    return None
