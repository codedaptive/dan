"""Jin selects the tests. Dan selects the level for the worktree."""
from pathlib import Path


def proof_level(root, env):
    path = Path(root)
    if path.name == "jj-integration":
        return "rit"
    parts = path.parts
    if "wo" in parts or "requests" in parts:
        return "zut"
    if "zwt" in parts or "zone" in parts or "zones" in parts:
        return "zit"
    return "rit" if env.get("CODETEAM_LANDING") == "1" else "zut"


def prove_words(binary, level, *, base=None, within=None):
    words = [binary, "prove", "--level", level]
    if base is not None:
        words.extend(("--base", base))
    if within is not None:
        words.extend(("--within", within))
    return [*words, "--json"]
