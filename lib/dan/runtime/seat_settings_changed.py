def seats_with_changed_settings(before: dict, after: dict) -> list[str]:
    """The seats of after, in its order, whose {settings path: digest} differs from before's."""
    return [seat for seat, digests in after.items() if digests != before.get(seat)]
