from dan.policy.ledger import tree_tokens


def stage_only_row(trees: str, tree_exists: bool) -> bool:
    """Whether a ledger row's tree field holds no `agent-` token and its tree does not exist (tree_exists: the caller's
    check that the field's tree tokens resolve to a folder), so the row's lead ids come only from its stage."""
    return not tree_exists and not any(w.strip().startswith("agent-") for w in tree_tokens(trees))
