import re
import shlex
from collections.abc import Iterator

INCLUDE_KEYS = ("include.", "includeif.")


def _numbered(envs):
    indices = [name.removeprefix("GIT_CONFIG_KEY_") for name in envs if re.fullmatch(r"GIT_CONFIG_KEY_[0-9]+", name)]
    count = envs.get("GIT_CONFIG_COUNT", "0").lstrip(" \t\n\r\v\f").removeprefix("+")
    readable = re.fullmatch(r"[0-9]+", count)
    count = count.lstrip("0") or "0"
    for index in sorted(indices, key=lambda n: (len(n), n)):
        source = f"GIT_CONFIG_KEY_{index}"
        key = envs[source]
        if key.lower().startswith(INCLUDE_KEYS):
            yield key, None, source
        elif index == "0" or not index.startswith("0"):
            if not readable:
                yield key, None, "GIT_CONFIG_COUNT"
            elif (len(index), index) < (len(count), count):
                value = f"GIT_CONFIG_VALUE_{index}"
                yield key, envs.get(value), value


def environment_config(envs: dict[str, str]) -> Iterator[tuple[str, str | None, str]]:
    yield from _numbered(envs)
    try:
        parameters = shlex.split(envs.get("GIT_CONFIG_PARAMETERS", ""))
    except ValueError:
        return
    for parameter in parameters:
        key, _, value = parameter.partition("=")
        yield key, value, "GIT_CONFIG_PARAMETERS"
