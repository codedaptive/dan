import shlex


def unreadable_parameters(envs: dict[str, str]) -> bool:
    """Whether GIT_CONFIG_PARAMETERS is set to a value that does not split into quoted entries."""
    try:
        shlex.split(envs.get("GIT_CONFIG_PARAMETERS", ""))
    except ValueError:
        return True
    return False
