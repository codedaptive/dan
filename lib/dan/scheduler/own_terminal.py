from dan.model.terminal import Terminal
from dan.seat.seat_labels import seat_labels


def own_terminal(terminal: Terminal | None, product: str, agent: str) -> bool:
    return terminal is not None and seat_labels(product, agent).items() <= terminal.labels.items()
