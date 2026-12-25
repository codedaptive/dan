from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.command_config import command_config


def _unreadable(value):
    return value is None or "$" in value or "`" in value


def refuse_ssh_command(ctx, given: list[str], cwd: str | None, envs: dict[str, str], *, packages_only: bool) -> None:
    """Judges each core.sshCommand among git's global words `given` as the command line git runs, under the seat's
    own rules (packages_only as check_command takes it). A --config-env value the guard cannot read is refused."""
    check_command = ctx.check_command
    for word, spec, option in command_config(given):
        key, _, value = spec.partition("=") if word == "-c" else spec.rpartition("=")
        if key.lower() != "core.sshcommand":
            continue
        if word == "--config-env":
            value = envs.get(value)
            if _unreadable(value):
                deny(f"{PKG_ROUTE}git with `{option}`: the guard cannot read the ssh command git would run; "
                     "set core.sshCommand with -c or run git without it")
        check_command(ctx, value, cwd, packages_only)
