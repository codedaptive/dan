"""The environment assignments that give a make command the same group words as a key."""
from dan.paths.env_name import env_name
from dan.zone._key_groups import _key_groups

_VARS = {"group=": "GROUP=", "test-group=": env_name("CODETEAM_TEST_GROUP") + "=", "env:": ""}


def _key_env(key: str) -> str:
    """The key's group words (in _key_groups order) as `N=V` assignments, space separated with one trailing space;
    "" when the key has none."""
    words = [next(v + w[len(p):] for p, v in _VARS.items() if w.startswith(p)) for w in _key_groups(key)]
    return " ".join(words) + " " if words else ""
