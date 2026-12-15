from __future__ import annotations

from dan.landing.review.layers import layer_violations
from dan.landing.review.publications import published_change
from dan.landing.shared.commands import die, git
from dan.manifest import reader
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def change_layer_changes(ports: LandingPorts, team: Team, key: str) -> tuple[list[str], str, str, list[dict]]:
    """layers --change: the layer violations at the published change's commit that its parent does not have, keyed
    on (from, to, manifest file) so a moved line is not new. Returns (the [layers] order read at the commit, the
    commit, the label cmd_layers prints, the new violations). Each side reads its [layers] order from the team manifest
    at its own commit (manifest_at); a manifest outside the repo is read from disk for both sides. A side whose
    manifest is in the repo but absent at its commit has no order and no violations; when the parent has none, every
    violation at the commit is new."""
    row = published_change(ports, team, key) or die(ports, f"{key}: not a published change")
    commit = row["commit"]
    order, found = layer_violations(team, commit, manifest_at(ports, team, commit), ports=ports)
    _, before = layer_violations(team, f"{commit}^", manifest_at(ports, team, f"{commit}^"), ports=ports)
    old = {_where(violation) for violation in before}
    return (
        order,
        commit,
        f"{commit} (new since {commit[:10]}^, change {row['change_id']})",
        [violation for violation in found if _where(violation) not in old],
    )


def _where(violation: dict) -> tuple[str, str, str]:
    """A violation without its manifest line number, so the same dependency on a moved line matches."""
    return violation["from"], violation["to"], violation["manifest"].rsplit(":", 1)[0]


def manifest_at(ports: LandingPorts, team: Team, ref: str) -> dict:
    """The team manifest as it was at ref, read from the repository by its path relative to team.repo. Outside the
    repository the disk copy is the only source, so team.m is returned. In the repository but not at ref, that ref has
    no manifest, so {} is returned: no [layers] order, so no violations at that ref. Only a missing manifest reads as
    no order: a bad ref still fails in layer_violations' ls-tree. A manifest at ref that is not valid TOML stops the
    command."""
    try:
        rel = team.manifest.relative_to(team.repo).as_posix()
    except ValueError:
        return team.m
    shown = git(ports, team.repo, "show", f"{ref}:{rel}", check=False)
    if shown.returncode != 0:
        return {}
    try:
        return reader.loads(shown.stdout)
    except reader.TOMLDecodeError as error:
        die(ports, f"{ref}:{rel}: not valid TOML: {error}")
