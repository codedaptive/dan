from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny


def refuse_include(command: str, includes: list[str]) -> None:
    deny(f"{PKG_ROUTE}{command} with {', '.join(f'`{option}`' for option in includes)}: "
         "included config can define a `!` alias the guard cannot read; run git without the config include")
