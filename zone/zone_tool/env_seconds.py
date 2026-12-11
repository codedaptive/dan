"""Seconds from the environment variable name, else default."""
import os


def env_seconds(name, default):
    """The number in the environment variable name; default when it is unset, empty or whitespace only."""
    return float(os.environ.get(name, "").strip() or default)
