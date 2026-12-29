def dispatch_key(order: str, revision: str) -> str:
    if not order or not revision:
        raise ValueError("a dispatch key needs a non-empty order and revision")
    return f"{len(order)}:{order}{revision}"
