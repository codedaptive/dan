from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_blast(team: Team, folder: Path, base: str) -> tuple[list[str], list[str]] | None:
    """blast's lines for G7 and its dependents' files, for the folder against base. ccting answers when the folder has
    a .codegraph/tessera.db and the ccting CLI is installed, else codegraph when it has a .codegraph/codegraph.db and
    the codegraph CLI. None without either, when blast fails, when ccting's completeness.indexState says "partial", or
    when the answer is in a shape read here as none. Integration has already moved and its position is recorded
    when this runs, so a bad answer falls back to the changed files rather than raising."""
    index = folder / ".codegraph"
    if (index / "tessera.db").exists() and host.shutil.which(host.CCTING):
        tool = host.CCTING
    elif (index / "codegraph.db").exists() and host.shutil.which(host.CG):
        tool = host.CG
    else:
        return None
    try:
        r = host.subprocess.run([tool, "blast", "-b", base, "-f", "json", "--strict", "-p", str(folder)],
                                capture_output=True, text=True)
        blast = host.json.loads(r.stdout)
        if (blast.get("completeness") or {}).get("indexState") == "partial":
            return None
        impacted = blast.get("impacted", [])
        lines = [f"  {seed['name']} ({seed['path']}:{seed['span']})" for seed in blast.get("seeds", [])]
        # One "called by" line per entry of the one impacted list, printed after all the seeds, not per seed.
        lines += [f"    called by {node['name']} ({node['path']}:{node['span'].split('-')[0].lstrip('L')})"
                  for node in impacted]
        return lines, [node["path"] for node in impacted]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
