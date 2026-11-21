"""Sorted group=, test-group= and env: words identifying which tests a record covers."""


def _key_groups(key):
    """Sorted group=, test-group= and env: words identifying which tests a record covers (an opt-in variable turns
    tests on, so a pass with it off never unlocks a whole rerun with it on)."""
    return tuple(sorted(w for w in key.split() if w.startswith(("group=", "test-group=", "env:"))))
