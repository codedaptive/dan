"""The two columns the deck's left side lays its team boxes into when it shows them two across."""


def two_across_columns(boxes: list[list]) -> tuple[list, list]:
    """(left, right): each box's rows, in order, appended whole to the column with fewer rows so far, the left one on
    a tie. A box is never split across the columns."""
    left, right = [], []
    for box in boxes:
        (left if len(left) <= len(right) else right).extend(box)
    return left, right
