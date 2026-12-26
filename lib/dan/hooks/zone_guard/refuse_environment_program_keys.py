from dan.hooks.session import Session
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.environment_config import environment_config
from dan.hooks.zone_guard.is_program_key import is_program_key
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.walls import walls


def refuse_environment_program_keys(ctx: Session, cmd: str, envs: dict[str, str]) -> None:
    if not (read_only_seat(ctx) or active(ctx) or walls(ctx)):
        return
    for key, _, source in environment_config(envs):
        if is_program_key(key):
            option = f"{source.replace('_VALUE_', '_KEY_')}={key}"
            deny(f"{GIT_ROUTE}`{cmd}` with `{option}`: the key makes git run a program, and git run under `{cmd}` "
                 "inherits it, which this seat may not set; run it without the pair")
