"""The text of one recovery delivery."""


def recovery_prompt(text: str, delivery_id: str) -> str:
    """`text` followed by the tag by which the transcript's turn for this delivery is found."""
    return f"{text} [delivery {delivery_id}]"
