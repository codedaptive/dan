"""lane_review_features: which other features the named work orders are under review in, for finding's refusal."""


def lane_review_features(rows: dict[str, dict], wos: list[str], feature: str) -> str:
    """"; <wo> is under review in feature <G>" for each of wos, in order, whose review row is pending under a feature
    other than feature (a row without one is its work order's own feature); "" when there is none."""
    return "".join(f"; {wo} is under review in feature {row.get('feature', wo)}" for wo in wos
                   if (row := rows.get(wo)) and row["state"] == "pending" and row.get("feature", wo) != feature)
