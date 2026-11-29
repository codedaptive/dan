from __future__ import annotations


def runs_ccjin(team: Team) -> bool:
    """Whether the team runs ccjin: its [land] root_files hold jin.toml, the top jin.toml every folder of a team on
    Tensile carries (SPEC-tatertot-stage5 §5)."""
    return "jin.toml" in (team.c("root_files", []) or [])
