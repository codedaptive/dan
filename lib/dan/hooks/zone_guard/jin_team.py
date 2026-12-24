"""Jin settings for one hook event."""
from collections.abc import Iterable

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.hand_step_folder import hand_step_folder
from dan.hooks.zone_guard.hand_step_live import hand_step_live
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.manifest.reader import uses_jin


PROVE = "ccjin prove --level <level> (zut in a request, zit in a zone, rit at landing)"


def jin_team(ctx) -> bool:
    return uses_jin(cached_manifest(ctx), strict=True)


def refuse_direct_run(ctx, cwd: str | None, words: list[str], env_values: Iterable[str] = ()) -> bool:
    if not jin_team(ctx):
        return False
    if hand_step_live(ctx, cwd, [*words, *env_values]):
        return True
    folder = hand_step_folder(ctx) or "<team home>/team/hand-steps"
    deny(PKG_ROUTE + f"Run tests only through {PROVE}. A rule-2 hand step lifts this for one folder: "
         f"the orchestrator writes {folder}/<name>.toml with folder, tool, reason, by, written, expires "
         "(at most 4 hours after written).")
