"""Jin settings for one hook event."""
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.manifest.landing import jin2
from dan.manifest.reader import uses_jin


def jin_team(ctx) -> bool:
    """The receipt marker still protects validation/jin writes."""
    return uses_jin(cached_manifest(ctx), strict=True)


def prove_only(ctx) -> bool:
    team = cached_manifest(ctx)
    return isinstance(team.get("land"), dict) and jin2(team)


def refuse_direct_run(ctx):
    if prove_only(ctx):
        deny(PKG_ROUTE + "Run tests only through ccjin prove.")
