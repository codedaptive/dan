from dan.hooks.words.config import OWNER_ROUTE
from dan.hooks.zone_guard.owner_words import owner_words
from dan.hooks.zone_guard.walls import walls


def lane_refusal(ctx, what: str, p: str) -> str:
    if not walls(ctx):
        return what
    return f"{OWNER_ROUTE}{what} {owner_words(ctx, p)}"
