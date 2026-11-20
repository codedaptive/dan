"""The name of a product's milestone task list, shared by the launch scripts (task_list_env) and the deck."""


def milestones_list_id(product: str) -> str:
    """The CLAUDE_CODE_TASK_LIST_ID of `product`'s milestone list: the orchestrator's and designers' list."""
    return f"{product}-milestones"
