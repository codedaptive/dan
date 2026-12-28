import re
from pathlib import Path

from dan.hooks.zone_guard.gitconfig_pointers import gitconfig_pointers


def could_name_config(ctx, part: str, *, prefix: bool = False) -> bool:
    names = {".gitconfig", "gitconfig", "config"}
    names.update(Path(value).name.casefold() for value in gitconfig_pointers(ctx.env))
    name = Path(part).name.casefold()
    suffix = re.split(r"\$[a-z_][a-z_0-9]*|\$[0-9]+|[$`*?\[\]{}]", name)[-1]
    if prefix:
        return any(target.startswith(name) if suffix == name else suffix in target for target in names)
    return name in names if suffix == name else any(target.endswith(suffix) for target in names)
