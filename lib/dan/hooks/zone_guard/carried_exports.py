from collections import ChainMap
from collections.abc import Iterator, Mapping
from string import Template

from dan.hooks.words.deny import deny
from dan.hooks.words.exports import exports
from dan.hooks.zone_guard.split_redirects import split_redirects

_VARIANT_LIMIT = 16


class CarriedExports:
    """The variables a command line's segments have set so far (exports), over `outer`, what the line starts with,
    and `session`, the hook's environment.
    variants() gives each reading a later segment is judged under: the latest values first, then none of them (an
    export in a subshell or a branch not taken reaches nothing), then each earlier value of a re-bound name. carry()
    expands each value as the shell does there, `$PWD` as the segment's folder (kept unknown when the folder is), and
    refuses the line at the re-binding that takes it past _VARIANT_LIMIT readings, naming the variable."""

    def __init__(self, outer: dict[str, str], session: Mapping[str, str]):
        self._outer = outer
        self._session = {name: value for name, value in session.items() if name != "PWD"}
        self._values: dict[str, list[str]] = {}
        self._latest: dict[str, str] = {}

    def carry(self, segment: list[str], folder: str | None) -> None:
        here = {"PWD": folder} if folder else {}
        variables = ChainMap(self._latest, self._outer, here, self._session)
        for name, value in exports(split_redirects(segment)[0], variables).items():
            if not folder:
                value = Template(value).safe_substitute(PWD="$UNKNOWN_PWD")
            if name not in self._values:
                self._values[name] = [self._outer[name]] if name in self._outer else []
            values = self._values[name]
            if value in values:
                values.remove(value)
            values.append(value)
            self._latest[name] = value
            if 2 + sum(len(bound) - 1 for bound in self._values.values()) > _VARIANT_LIMIT:
                deny(f"the guard cannot judge more than {_VARIANT_LIMIT} readings of the exports on this line "
                     f"(`{name}` re-bound); split the line, or set `{name}` fewer times on it")

    def variants(self) -> Iterator[dict[str, str]]:
        yield self._latest.copy()
        if self._latest:
            yield {}
        for name, values in self._values.items():
            for value in values[:-1]:
                yield {**self._latest, name: value}
