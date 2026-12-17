"""Jin settings for one hook event."""
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.manifest.reader import uses_jin


PROVE = "ccjin prove --level <level> (zut in a request, zit in a zone, rit at landing)"


def jin_team(ctx) -> bool:
    return uses_jin(cached_manifest(ctx), strict=True)


def refuse_direct_run(ctx):
    if jin_team(ctx):
        deny(PKG_ROUTE + f"Run tests only through {PROVE}.")
