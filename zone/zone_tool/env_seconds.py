"""Seconds from the environment variable name, else default."""
import os


def env_seconds(name, default):
    return float(os.environ.get(name) or default)
