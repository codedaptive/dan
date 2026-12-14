"""grant_key: which counted whole-run key a `zone-tool grant` names."""
from pathlib import Path

from dan.zone._key_parts import _key_parts
from dan.zone.key_short import key_short

# The words zone.mk puts after a key's DIR (owns= in a repo with no makefile of its own; group=, test-group=, env:
# when set; cmd= for a ZONE_TEST_ONE_CMD other than the default): every other word of a grant names the DIR.
_OPTIONS = ("owns=", "group=", "test-group=", "cmd=", "env:")


def _spelled(words, root: Path, *, ports) -> set[str]:
    """The words as a set, the DIR in lane_rel_path's spelling, so "./pk/A" and "pk/A" name the same DIR."""
    return {w if w.startswith(_OPTIONS) else ports.rules.lane_rel_path(w, root) for w in words}


def grant_key(counted, words, root: Path, *, ports) -> tuple[str | None, list[str]]:
    """(key, matches) for the grant's words against the counted keys: words starting with `one` (a full key) or
    `review` (a review grant, `review <unit>`) are stored as given, with no matches. Otherwise a counted `one` key
    matches when its short form (key_short) has the same words in any order, its DIR compared through lane_rel_path. One match: (key, [key]); several:
    (None, matches); none: (None, [])."""
    if words and words[0] in ("one", "review"):
        return " ".join(words), []
    want = _spelled(words, root, ports=ports)
    matches = [k for k in counted if _key_parts(k)[0] == "one"
               and _spelled(key_short(k).split(), root, ports=ports) == want]
    return (matches[0] if len(matches) == 1 else None), matches
