"""A dict reading, or {} for anything else."""


def _mapping(x):
    return x if isinstance(x, dict) else {}
