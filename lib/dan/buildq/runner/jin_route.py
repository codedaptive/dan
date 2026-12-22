def jin_route(estimate_min: float | None, overran: bool, cutoff_min: float,
              team_free: bool, pool_free: bool) -> tuple[str | None, str]:
    if estimate_min is None:
        reason = "no stored time"
    elif overran:
        reason = "overran last time"
    elif estimate_min < cutoff_min:
        reason = f"estimate {estimate_min:g} min under cutoff"
        if pool_free:
            return "pool", reason
        if not team_free:
            return None, "pool and team slot busy"
    else:
        reason = f"estimate {estimate_min:g} min over cutoff"
    return ("team", reason) if team_free else (None, "team slot busy")
