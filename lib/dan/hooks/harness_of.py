from dan.model.harness import Harness


def harness_of(tool_name: str) -> Harness:
    return Harness.CLAUDE_CODE if tool_name in ("Agent", "Task") else Harness.CODEX
