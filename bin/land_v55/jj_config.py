from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def jj_config(team: Team) -> Path:
    """Write the team's jj config (the repo's git identity, or the tool's own) and return its path."""
    path = team.dir / "jj-config.toml"
    name = host.git(team.repo, "config", "user.name", check=False).stdout.strip()
    email = host.git(team.repo, "config", "user.email", check=False).stdout.strip()
    host.codeteam_jj.write_config(path, user_name=name or "codeteam-land", user_email=email or "codeteam@local",
                             auto_track=tuple(team.c("jj_auto_track", ()) or ()))
    return path
