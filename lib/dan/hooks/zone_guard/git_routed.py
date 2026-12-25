from dan.hooks.words.config import GIT_ROUTE, ROUTES
from dan.model.errors import Denied


def git_routed(error: Denied) -> Denied:
    """`error` itself when its text already names a route, else the same refusal sent to GIT_ROUTE."""
    return error if str(error).startswith(ROUTES) else Denied(f"{GIT_ROUTE}{error}", error.ask)
