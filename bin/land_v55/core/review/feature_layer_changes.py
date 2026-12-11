# feature_layer_changes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def feature_layer_changes(team: Team, feature: str, ref: str, found: list[dict]) -> tuple[str, list[dict]]:
    fr = load_feature(team, feature)
    wos = fr["rounds"][-1]["wos"] if fr["rounds"] else [row["wo"] for row in fr["landed"]]
    hashes = [row["hash"] for row in fr["landed"] if row["wo"] in wos and row.get("hash")]
    if not hashes:
        die(f"feature {feature} has no landed work order with a hash")
    first = min(hashes, key=lambda h: int(out(team.repo, "rev-list", "--count", h)))
    _, before = layer_violations(team, f"{first}^")
    key = lambda violation: (violation["from"], violation["to"], violation["manifest"].rsplit(":", 1)[0])
    old = {key(violation) for violation in before}
    return f"{ref} (new since {first[:10]}^, feature {feature})", [violation for violation in found if key(violation) not in old]
