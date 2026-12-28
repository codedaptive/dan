from collections.abc import Iterator, Mapping
from pathlib import Path


def gitconfig_pointers(env: Mapping[str, str]) -> Iterator[str]:
    for key in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        value = env.get(key)
        if value and Path(value) != Path("/dev/null"):
            yield value
