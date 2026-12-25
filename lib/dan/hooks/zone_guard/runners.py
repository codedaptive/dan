from dan.hooks.zone_guard.parallel_no_value_letters import PARALLEL_NO_VALUE_LETTERS
from dan.hooks.zone_guard.runner import Runner

RUNNERS = {
    "docker": Runner(2, program_slot=True, flag_letters="ditPq"),
    "podman": Runner(2, program_slot=True, flag_letters="dit"),
    "kubectl": Runner(2, program_slot=True, flag_letters="itq"),
    "parallel": Runner(0, program_slot=True, flag_letters=PARALLEL_NO_VALUE_LETTERS),
    "patch": Runner(-1),
    "python": Runner(0),
    "python3": Runner(0),
}
