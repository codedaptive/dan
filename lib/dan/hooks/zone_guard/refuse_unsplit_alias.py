from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny


def refuse_unsplit_alias(command: str, text: str) -> None:
    """Refuses the git command `command` for an alias whose `text` (its value or expansion) has an unclosed quote."""
    deny(GIT_ROUTE + f"{command}: the guard cannot read the alias (its {text} does not split into words), and a lane "
         "may not move its zone ref (the guard's generated-write check reads the request's base from it); "
         "run the git commands the alias stands for by name")
