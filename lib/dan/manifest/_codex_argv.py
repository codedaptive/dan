from __future__ import annotations

from collections.abc import Sequence


def _is_model(arg: str) -> bool:
    return arg.startswith("-m") or arg == "--model" or arg.startswith("--model=")


def _is_override(arg: str) -> bool:
    return (arg.startswith("-c") or arg in ("--config", "--oss", "--local-provider")
            or arg.startswith(("--config=", "--local-provider=")))


def _profile_names(args: list[str]) -> list[str]:
    names = []
    for arg, following in zip(args, [*args[1:], ""]):
        if arg in ("-p", "--profile"):
            names.append(following)
        elif arg.startswith("--profile="):
            names.append(arg.removeprefix("--profile="))
        elif arg.startswith("-p"):
            names.append(arg[2:])
    return names


def _codex_argv(argv: Sequence[str], stem: str) -> tuple[str, str] | None:
    args = list(argv[1:])
    models = [arg for arg in args if _is_model(arg)]
    if len(models) != 1:
        return "model-flag", f"-m/--model given {len(models)} times"
    overrides = [arg for arg in args if _is_override(arg)]
    if overrides:
        return "override-flag", overrides[0]
    names = _profile_names(args)
    if names != [stem]:
        return "profile-flag", f"-p/--profile names {names}, expected [{stem!r}]"
    return None
