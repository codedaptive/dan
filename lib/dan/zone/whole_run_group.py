from collections.abc import Iterable

from dan.paths.env_name import env_name
from dan.zone.run_group import test_group


def whole_run_group(words: Iterable[str]) -> str:
    """Return the key's test-group= value, else its group= value, else unit."""
    environ: dict[str, str] = {}
    for word in words:
        if word.startswith("test-group="):
            environ.setdefault(env_name("CODETEAM_TEST_GROUP"), word.removeprefix("test-group="))
        elif word.startswith("group="):
            environ.setdefault("GROUP", word.removeprefix("group="))
    return test_group(environ)
