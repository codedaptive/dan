"""Sorted group=, test-group= and env: words: the key words the whole-run guard compares (cmd= is not one)."""


def _key_groups(key):
    """Sorted group=, test-group= and env: words, the ones the whole-run guard compares between keys (an opt-in
    variable turns tests on, so a pass with it off never unlocks a whole rerun with it on). cmd= is not one: a pass
    by any command in the same groups counts."""
    return tuple(sorted(w for w in key.split() if w.startswith(("group=", "test-group=", "env:"))))
