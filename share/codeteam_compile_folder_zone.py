"""The zone a failing compile step goes to: the zone owning its folder (rule 13, Bob 2026-11-17; SPEC v5.5 section 8
step 3).

Rule 13: "A failure in a batch is sent back to the zone that owns the failing code." A compile step is named
"compile <zone> (<folder>)", and the code that fails is the folder's, so its owner is the folder's owner, which may not
be the zone in the name. A name is a compile step when it starts with "compile ", holds " (" and ends with ")";
codeteam-land routes by this rule through compile_step_owner. "compile batch (<cause>)" (codeteam_batch_name.BATCH)
holds a refusal cause in its parentheses, not a folder, so it goes to orc without asking for an owner.
"""

from collections.abc import Callable

from codeteam_batch_name import BATCH


def compile_folder_zone(name: str, folder_owner: Callable[[str], str]) -> str | None:
    """orc for the compile batch step; folder_owner(<folder>) for another "compile <zone> (<folder>)" step; else
    None."""
    if not (name.startswith("compile ") and " (" in name and name.endswith(")")):
        return None
    if name.startswith(BATCH):
        return "orc"
    return folder_owner(name.split(" (", 1)[1][:-1])
