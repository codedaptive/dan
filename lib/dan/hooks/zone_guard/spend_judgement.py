from dan.hooks.words.deny import deny


def spend_judgement(ctx, budget: int) -> None:
    """Charge one substitution or glob body under one (folder, stdin) pair."""
    ctx.state.SUBSTITUTIONS_JUDGED += 1
    if ctx.state.SUBSTITUTIONS_JUDGED > budget:
        deny(f"the guard cannot judge this many command substitutions ({budget}, counting each under "
             "every folder its line runs in); run them on lines of their own")
