from collections.abc import Sequence

from dan.model.codex_overrides import CODEX_OVERRIDES


def _is_model(arg: str) -> bool:
    return arg.startswith("-m") or arg == "--model" or arg.startswith("--model=")


def _is_override(arg: str) -> bool:
    return arg.startswith("-c") or arg.partition("=")[0] in CODEX_OVERRIDES


def _codex_argv(argv: Sequence[str], stem: str) -> tuple[str, str] | None:
    args = list(argv[1:])
    models = [arg for arg in args if _is_model(arg)]
    if len(models) != 1:
        return "model-flag", f"-m/--model given {len(models)} times"
    overrides = [arg for arg in args if _is_override(arg)]
    if overrides:
        return "override-flag", overrides[0]
    profiles = [(arg, following) for arg, following in zip(args, [*args[1:], ""])
                if arg.startswith(("-p", "--profile"))]
    flag, path = profiles[0] if profiles else ("", "")
    if len(profiles) != 1 or flag != "-p" or not path.startswith("/") or not path.endswith(f"/{stem}.toml"):
        return "profile-flag", f"expected one -p naming the absolute profile snapshot {stem}.toml, got {profiles}"
    return None
