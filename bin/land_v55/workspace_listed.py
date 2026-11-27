from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def workspace_listed(team: Team, rec: dict, cfg: Path) -> bool:
    """Whether jj's workspace list of team.repo, read without snapshotting, names rec["workspace"]. A failing list
    dies (exit 1) naming the folder it was to check."""
    try:
        listed = host.codeteam_jj._jj(["--ignore-working-copy", "workspace", "list"], team.repo, cfg, None).stdout
    except host.codeteam_jj.JjError as e:
        host.die(f"{rec['wo']}: cannot list jj workspaces to check {rec['tree']}: {e}", 1)
    return rec["workspace"] in {line.split(":", 1)[0] for line in listed.splitlines()}
