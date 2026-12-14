"""The split of new patrol findings into those that wake the orchestrator and those that ride along."""
from dan.lists.lists_prefix import LISTS
from dan.model import patrol as patrol_mod


def patrol_wakes(new: list[str]) -> tuple[list[str], list[str]]:
    """(wake, rest): a finding wakes when it names stopped work (patrol.WAKES) and is not a task-list exception
    line, whose subject is free text and so may hold a WAKES word by chance; rest is every other finding, in
    order."""
    wake = [x for x in new if not x.startswith(LISTS) and any(w in x for w in patrol_mod.WAKES)]
    return wake, [x for x in new if x not in wake]
