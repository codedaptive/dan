from collections.abc import Mapping

from dan.adapters.terminals import SocketTerminals
from dan.model.team_session import team_session


def team_terminals(product: str, environ: Mapping[str, str]) -> SocketTerminals | None:
    return SocketTerminals.for_session(team_session(product), environ)
