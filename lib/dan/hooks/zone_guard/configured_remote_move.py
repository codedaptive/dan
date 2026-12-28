from dan.hooks.zone_guard.config_entries import config_entries
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.remote_config_move import remote_config_move
from dan.hooks.zone_guard.unreadable_config import unreadable_config

# The keys each kind of command writes refs from (`git help config`): a fetch every remote.<name>.fetch (its
# remote's refspecs with none given, and the remote-tracking refs it updates beside the ones given); a push with no
# refspec its remote.<name>.push, remote.<name>.mirror and push.default.
_KEYS = {
    "fetch": r"^remote\..*\.fetch$",
    "push": r"^(remote\..*\.(push|mirror)|push\.default)$",
}


def configured_remote_move(ctx, kind, folder, args, envs, extra):
    """The first config setting a `kind` ("fetch" or "push") command reads that would write a zone ref or every
    branch (remote_config_move), as `KEY VALUE`, else None. The config is read as the git command `args` (the words
    after `git`) reads it, with `envs` (its VAR=value prefix) and `extra` (the -c and --config-env options its alias
    expansions carried): read_config's `git config -z --get-regexp <the keys>`. Every remote's keys are read,
    whichever remote the command names. A config the guard cannot read is returned as a word naming why: one set
    from `$`, a backtick or `~` (unreadable_config), or one git cannot read (exit above 1: a missing -C folder),
    since its refs are unknown."""
    unknown = unreadable_config(ctx, args, envs, extra)
    if unknown:
        return f"config set from `$`, a backtick or `~` ({', '.join(unknown)})"
    found = read_config(ctx, folder, args, envs, extra, ["-z", "--get-regexp", _KEYS[kind]])
    if found.returncode > 1:
        return f"config ({(found.error_text().strip().splitlines() or [f'exit {found.returncode}'])[-1]})"
    for key, value in config_entries(found):
        if remote_config_move(key, value):
            return f"{key} {value}" if value is not None else key
    return None
