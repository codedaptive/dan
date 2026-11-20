"""The teams the savings panel places lines under: every manifest the deck reads, not only the teams it shows."""


def savings_teams(manifests, rows, load_v1) -> list[dict]:
    """One team dict per manifest, in manifests order. A manifest whose str path is a row's "manifest" gives that
    row; any other is loaded with load_v1(path) (a v1 Team) into {"name", "root", "manifest"}. A manifest whose
    load raises an Exception or SystemExit is left out."""
    by_manifest = {row.get("manifest"): row for row in rows}
    teams = []
    for path in manifests:
        row = by_manifest.get(str(path))
        if row is None:
            try:
                team = load_v1(path)
            except (Exception, SystemExit):
                continue
            row = {"name": team.product, "root": str(team.root), "manifest": str(path)}
        teams.append(row)
    return teams
