"""('one', DIR, filters) for a zone-test-one key."""


def _key_parts(key):
    """('one', DIR, filters) for a zone-test-one key; filters excludes owns=, group=, test-group=, cmd= and env: words
    (zone.mk's opt-in variables, D353: a run with one on is still a whole run of DIR)."""
    w = key.split()
    if len(w) < 2 or w[0] != "one":
        return None, None, []
    return w[0], w[1], [x for x in w[2:] if not x.startswith(("owns=", "group=", "test-group=", "cmd=", "env:"))]
