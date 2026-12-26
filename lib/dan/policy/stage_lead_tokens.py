import re


def stage_lead_tokens(stage: str) -> list[str]:
    return [f"agent-{agent}" for agent in re.findall(r"\Alead ([A-Za-z0-9]+)\b(?!-)", stage)]
