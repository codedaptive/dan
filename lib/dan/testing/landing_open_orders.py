from dan.landing.shared.open_orders_local import LocalOpenOrders


class MemoryOpenOrders(LocalOpenOrders):
    """The local queries over the supplied ports' in-memory files, so the stand-in cannot drift from them."""
