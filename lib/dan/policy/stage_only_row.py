from dan.policy.ledger import tree_tokens


def stage_only_row(trees: str) -> bool:
    """Whether a ledger row's tree field holds no tree token, so the row's lead ids come only from its stage."""
    return not tree_tokens(trees)
