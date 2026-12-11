from __future__ import annotations

host: object


def crosses_zones(team: Team, zone: str, commit: str) -> bool:
    """Whether the squash at commit reaches a zone other than zone (SPEC v5.5 §8, "A squash that crosses no zone lands
    at once"): never when it is comment-only, else when reach over its diff against its parent names another zone. The
    tree read is the integration folder, as G7 reads it, or the team repository before that folder is made."""
    if host.comment_only_squash(team, commit):
        return False
    folder = team.root / host.INTEGRATION_FOLDER
    tree = folder if folder.exists() else team.repo
    zones = host.reach(team, tree, host.changed_files(tree, f"{commit}^", commit), base=f"{commit}^")
    return any(other != zone for other in zones)
