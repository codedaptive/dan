from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def integration_builder(team: Team) -> str | None:
    """The integrator's session name: the name of the manifest's [[assistants]] entry whose agent is
    integration-builder, else None."""
    return next((assistant.get("name") for assistant in team.m.get("assistants") or []
                 if assistant.get("agent") == "integration-builder"), None)
