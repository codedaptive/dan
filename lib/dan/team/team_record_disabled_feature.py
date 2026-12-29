"""Name in a seat's run record a feature that is off for it."""
from dan.team.team import Team


def record_disabled_feature(team: Team, key: str, feature: str) -> None:
    features = team.load_state().get(key, {}).get("disabled_features", [])
    if feature not in features:
        team.update_state(key, {"disabled_features": [*features, feature]})
