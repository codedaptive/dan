from dan.layout.placement import Placement


def refused(placement: Placement) -> bool:
    return not placement.inside or placement.output
