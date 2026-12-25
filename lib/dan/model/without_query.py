"""A location up to its first "?" or "#"."""
from dan.model.query_marks import QUERY_MARKS


def without_query(location: str) -> str:
    for mark in QUERY_MARKS:
        location = location.partition(mark)[0]
    return location
