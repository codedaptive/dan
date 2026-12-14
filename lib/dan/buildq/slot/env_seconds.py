"""Reads a time knob (seconds) for the build queue client from the environment."""


def env_seconds(env, name: str, default: float) -> float:
    """The number in the environment variable name; default when it is unset, empty or whitespace only; any other
    value float() cannot read raises ValueError."""
    return float(env.get(name, "").strip() or default)
