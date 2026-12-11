"""The header of one message in a prompt."""
from collections.abc import Mapping


def prompt_header(m: Mapping[str, object]) -> str:
    """Format the header shared by outgoing bundles and held-message matching."""
    return f"#{m['id']} {m['kind']} from {m['sender']} to {m['recipient']}:"
