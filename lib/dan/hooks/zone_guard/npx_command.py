from dan.hooks.words.runner_command import RUNNER_COMMAND, runner_command
from dan.hooks.words.wrapper_options import wrapper_options

_LONGS = {
    "--package": "p", "--call": "c", "--yes": "y", "--no": "!", "--no-install": "!",
    "--quiet": "q", "--help": "h", "--version": "v", "--cache": "#", "--userconfig": "#",
    "--registry": "#", "--workspace": "w", "--prefix": "C",
    **dict.fromkeys(("--silent", "--prefer-offline", "--prefer-online", "--offline"), "!"),
}
_WORKSPACE = "$WORKSPACE"


def npx_command(args: list[str]) -> tuple[str | list[str], str | None]:
    """What npx runs with its arguments `args`, and the folder word its options name. The first is the command words
    after its options, or its -c line under sh -c; `npx` (a str, a test run to refuse) for an option the table does
    not name or a command word starting with `-` (runner_command). The second is the last -C or --prefix value as
    written, `$WORKSPACE` with -w or --workspace (npm picks that folder, so it is unknown), None with neither."""
    i, opts = wrapper_options(args, 0, "pcwC#", longs=_LONGS)
    folder = _WORKSPACE if "w" in opts else opts.get("C")
    line = runner_command(args[i:], opts, list)
    if line == RUNNER_COMMAND:
        return "npx", folder
    return (["sh", "-c", opts["c"]] if "c" in opts else line), folder
