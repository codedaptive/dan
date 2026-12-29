from dan.model.team_memory_error import TeamMemoryError


def require_seat(seat: str) -> None:
    if seat in ("", ".", "..") or "/" in seat:
        raise TeamMemoryError(f"invalid seat {seat}")
