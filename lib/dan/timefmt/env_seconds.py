"""Read a duration in seconds from a supplied environment."""


def env_seconds(name: str, default: float, *, env) -> float:
    """The number in the environment variable name; default when it is unset, empty or whitespace only; any other
    value float() cannot read raises ValueError."""
    return float(env.get(name, "").strip() or default)
