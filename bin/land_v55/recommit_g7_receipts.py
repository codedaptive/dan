from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def recommit_g7_receipts(team: Team, rec: dict, landed: dict, folder: Path, cfg: Path) -> None:
    """Commit again the receipts rec's G7 receipts commit held under validation/jin/, read from git (a path the
    commit deleted, which git show cannot read, as None), as commit_g7_receipts records them; save landed."""
    if receipts := rec.get("g7_receipts"):
        commit = receipts["commit"]
        paths = host.out(team.repo, "diff", "--name-only", f"{commit}^", commit, "--", "validation/jin/").splitlines()
        shown = {path: host.subprocess.run(["git", "show", f"{commit}:{path}"], cwd=team.repo, capture_output=True)
                 for path in paths}
        new = host.commit_receipts(folder, "G7", {path: s.stdout if s.returncode == 0 else None
                                                  for path, s in shown.items()}, cfg)
        if new:
            host.record_positions(team, {f"refs/heads/{team.integration}": new}, "receipts: G7")
            landed["g7_receipts"] = {"commit": new, "held": receipts["held"]}
    host.save_record(team.dir / host.LANDING_FILE, landed)
