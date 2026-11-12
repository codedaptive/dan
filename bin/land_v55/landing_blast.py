from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_blast(team: Team, folder: Path, base: str) -> tuple[list[str], list[str]] | None:
    """codegraph blast's lines for G7 and its dependents' files, for the folder against base; None without an index or
    a CLI, or when blast fails, gives no answer in time or answers in a shape read here as none. Integration has
    already moved and its position is recorded when this runs, so a bad answer falls back to the changed files rather
    than raising."""
    if not (folder / ".codegraph").exists() or not host.shutil.which(host.CG):
        return None
    try:
        r = host.subprocess.run([host.CG, "blast", "-b", base, "-f", "json", "--strict", "-p", str(folder)],
                           capture_output=True, text=True, timeout=int(team.c("interface_timeout_s", 180)))
        blast = host.json.loads(r.stdout)
        impacted = blast.get("impacted", [])
        lines = [f"  {seed['name']} ({seed['path']}:{seed['span']})" for seed in blast.get("seeds", [])]
        # One "called by" line per entry of the one impacted list, printed after all the seeds, not per seed.
        lines += [f"    called by {node['name']} ({node['path']}:{node['span'].split('-')[0].lstrip('L')})"
                  for node in impacted]
        return lines, [node["path"] for node in impacted]
    except (host.subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
