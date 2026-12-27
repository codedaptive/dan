from dan.hooks.session import Session
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.walls import walls


def program_key_seat(ctx: Session) -> bool:
    """Whether this seat may not set a config key that makes git run a program."""
    return bool(read_only_seat(ctx) or active(ctx) or walls(ctx))
