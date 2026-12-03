"""Reads a time knob (seconds) for the build queue client from the environment."""
import os


def env_seconds(name: str, default: float) -> float:
    """The number in the environment variable name; default when it is unset, empty or whitespace only; any other
    value float() cannot read raises ValueError."""
    return float(os.environ.get(name, "").strip() or default)
