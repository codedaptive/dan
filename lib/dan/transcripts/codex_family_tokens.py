from collections.abc import Callable

from dan.transcripts.codex_rollout import CodexRollout
from dan.transcripts.codex_tokens import CodexTokens


def codex_family_tokens(rollout: CodexRollout, family_of: Callable[[str], str]) -> dict[str, CodexTokens]:
    families: dict[str, CodexTokens] = {}
    for model, tokens in rollout.by_model.items():
        family = family_of(model)
        families[family] = families.get(family, CodexTokens()) + tokens
    return families
