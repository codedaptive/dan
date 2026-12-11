"""The environment assignments that give a make command the same group words as a key."""
from zone_tool._key_groups import _key_groups

# zone.mk turns these variables into the key's group words; a clearing command sets them again so that its record
# is in the same groups as the run it clears.
_VARS = {"group=": "GROUP=", "test-group=": "CODETEAM_TEST_GROUP=", "env:": ""}


def _key_env(key: str) -> str:
    """The key's group words (in _key_groups order) as `N=V` assignments, space separated with one trailing space;
    "" when the key has none."""
    words = [next(v + w[len(p):] for p, v in _VARS.items() if w.startswith(p)) for w in _key_groups(key)]
    return " ".join(words) + " " if words else ""
