from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ready_to_builder(team: Team, zone: str, change_id: str, commit: str, when: str = "it waits to land") -> None:
    """After an approval is saved, one READY to the integration builder (Nagatha: the [[assistants]] entry whose agent
    is integration-builder) naming zone/<zone>, the change and the commit, then `when` (when it lands), so she knows a
    squash waits to land. A team with no such entry is told nothing; the approval stands either way."""
    builder = next((assistant.get("name") for assistant in team.m.get("assistants") or []
                    if assistant.get("agent") == "integration-builder"), None)
    if builder is None:
        return
    team.notify(builder, "READY", f"approved {change_id} from zone/{zone} at {commit}: {when}")
