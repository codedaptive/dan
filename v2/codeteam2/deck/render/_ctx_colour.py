"""A context fill's heat colour."""


def _ctx_colour(p):
    """Context heats up at 30%, 40% and 50% to make rising fill visible (SPEC-deck-motion §B1);
    an unknown fill is amber."""
    if p is None:
        return "amber"
    return "green" if p < 30 else "amber" if p < 40 else "orange" if p < 50 else "salmon"
