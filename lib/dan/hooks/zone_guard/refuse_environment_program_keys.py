from dan.hooks.session import Session
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.line_settings import line_settings
from dan.hooks.zone_guard.program_key_seat import program_key_seat
from dan.hooks.zone_guard.refuse_program_settings import refuse_program_settings
from dan.hooks.zone_guard.segment_prefix import UNREAD_EXPORT
from dan.hooks.zone_guard.unread_parameters import unread_parameters


def refuse_environment_program_keys(ctx: Session, cmd: str, envs: dict[str, str]) -> None:
    if not program_key_seat(ctx):
        return
    if unread_parameters(envs):
        deny(f"{GIT_ROUTE}`{cmd}` with `GIT_CONFIG_PARAMETERS`: the guard cannot read the config that git run under "
             f"`{cmd}` inherits; run it without the variable")
    refuse_program_settings(line_settings([], envs), f"`{cmd}`",
                            f"and git run under `{cmd}` inherits it, which this seat may not set; run it without the "
                            "pair")
    if UNREAD_EXPORT in envs:
        deny(f"{GIT_ROUTE}`{cmd}` after an export name the guard cannot read (a `$` or backtick in an export's name, "
             f"or eval text holding one or that the guard cannot parse): it cannot tell whether `{cmd}` inherits "
             "`GIT_CONFIG_GLOBAL` or another program key, so this seat may not run it; write the export names and the "
             "eval text out literally")
