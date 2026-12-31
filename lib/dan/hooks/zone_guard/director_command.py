import os
from collections.abc import Callable

from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.manifest.seats import seat_name


def _recipients(manifest: dict, to: str, is_user: Callable[[str], bool]) -> bool:
    names = {name.strip().lower() for name in to.split(",") if name.strip()}
    if not names or "all" in names:
        return False
    allowed = {"creator", "codeteam", seat_name(manifest, "orchestrator").lower(),
               seat_name(manifest, "designer").lower()}
    return all(name in allowed or is_user(name) for name in names)


def director_command(ctx, words: list[str], cwd: str) -> bool:
    if words == [str(ctx.CT_HOME / "bin" / "codeteam"), "milestone", ctx.manifest, "--read"]:
        return True
    words = [word for word in words if word != "--no-wake"]
    if not words:
        return False
    program = os.path.basename(words[0])
    if program == "codeteam-question":
        return True
    return program == "codeteam2" and _codeteam2(ctx, words, cwd)


def _codeteam2(ctx, words: list[str], cwd: str) -> bool:
    if len(words) < 2:
        return False
    if words[1] == "status":
        return True
    if words[1] != "say" or len(words) < 8:
        return False
    return _say(ctx, words, cwd)


def _say(ctx, words: list[str], cwd: str) -> bool:
    if words[3].startswith("link:") or words[4] != ctx.LANE:
        return False
    path = os.path.join(cwd, os.path.expanduser(words[2]))
    if os.path.normpath(path) != os.path.normpath(ctx.manifest):
        return False
    manifest = manifest_table(ctx)
    if any(isinstance(entry, dict) and entry.get("name") == words[3] and entry.get("external")
           for entry in manifest.get("assistants", [])):
        return False
    if words[5].upper() == "REPORT":
        return words[3] == "reports" and os.path.basename(words[6]) == words[6] and words[6].endswith(".md")
    return _recipients(manifest, words[6], ctx.ports.is_user)
