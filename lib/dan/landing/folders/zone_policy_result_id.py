from uuid import uuid4


def zone_policy_result_id(name: str) -> str:
    return f"{name}-{uuid4().hex[:12]}"
