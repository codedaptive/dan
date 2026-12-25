from dan.hooks.zone_guard.check_command_word import INPUT


def unknown_config(text: str) -> dict[str, str]:
    """The environment that marks git config as possibly redirected for the commands in `text`, which a shell parses
    again: GIT_CONFIG_GLOBAL set to an unknown value when `text` holds a `$` or a backtick of its own (INPUT is the
    guard's), since what that becomes may hold an export, as config_exports reads a shell's -c line; else empty."""
    own = text.replace(INPUT, "")
    return {"GIT_CONFIG_GLOBAL": "$"} if "$" in own or "`" in own else {}
