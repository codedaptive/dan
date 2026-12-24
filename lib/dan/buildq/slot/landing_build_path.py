import os
from collections.abc import Callable, Iterator, Mapping
from itertools import pairwise

from dan.buildq.slot.client import gated
from dan.paths.env_name import env_name


def _path_values(name: str, args: list[str]) -> Iterator[tuple[int, str]]:
    if name == "xcodebuild":
        if ("-configuration", "Release") in pairwise(args):
            return
        for i, arg in enumerate(args[:-1]):
            if arg == "-derivedDataPath":
                yield i + 1, ""
        return

    end = args.index("--") if "--" in args else len(args)
    for i in range(end):
        flag, separator, _ = args[i].partition("=")
        if flag not in ("--scratch-path", "--build-path"):
            continue
        if separator:
            yield i, flag + "="
        elif i + 1 < end:
            yield i + 1, ""


def landing_build_path(
    env: Mapping[str, str], name: str, args: list[str], top: Callable[[], str | None]
) -> list[str]:
    result = args.copy()
    if env.get(env_name("CODETEAM_LANDING")) != "1" or name not in ("swift", "xcodebuild") or not gated(name, args):
        return result
    path = None
    for index, prefix in _path_values(name, args):
        if path is None:
            root = top()
            if root is None:
                return result
            path = os.path.join(root, "DerivedData", "landing-own")
        result[index] = prefix + path
    return result
