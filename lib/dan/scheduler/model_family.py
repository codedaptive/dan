"""model_family: a model name without its version (SPEC-api-retry-wait §2.1)."""


def model_family(model):
    """`claude-opus-5-5` -> `opus`: the dash-separated words left once `claude` and every word starting with a
    digit are dropped, joined by `-`; None for no model, `""` or Claude Code's `<synthetic>` error records."""
    if not model or model == "<synthetic>":
        return None
    return "-".join(w for w in model.split("-") if w != "claude" and not w[:1].isdigit()) or None
