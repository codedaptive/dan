from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def change_layer_changes(team: Team, key: str) -> tuple[list[str], str, str, list[dict]]:
    """layers --change: the layer violations at the published change's commit that its parent does not have, keyed
    on (from, to, manifest file) so a moved line is not new. Returns (the [layers] order read at the commit, the
    commit, the label cmd_layers prints, the new violations). Each side reads its [layers] order from the team manifest
    at its own commit (manifest_at); a manifest outside the repo is read from disk for both sides. A side whose
    manifest is in the repo but absent at its commit has no order and no violations; when the parent has none, every
    violation at the commit is new."""
    row = host.published_change(team, key) or host.die(f"{key}: not a published change")
    commit = row["commit"]
    order, found = host.layer_violations(team, commit, host.manifest_at(team, commit))
    _, before = host.layer_violations(team, f"{commit}^", host.manifest_at(team, f"{commit}^"))
    old = {_where(violation) for violation in before}
    return (order, commit, f"{commit} (new since {commit[:10]}^, change {row['change_id']})",
            [violation for violation in found if _where(violation) not in old])


def _where(violation: dict) -> tuple[str, str, str]:
    """A violation without its manifest line number, so the same dependency on a moved line matches."""
    return violation["from"], violation["to"], violation["manifest"].rsplit(":", 1)[0]
