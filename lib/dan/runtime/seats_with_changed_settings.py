def seats_with_changed_settings(before: dict, after: dict) -> list[str]:
    return [seat for seat, digests in after.items() if digests != before.get(seat)]
