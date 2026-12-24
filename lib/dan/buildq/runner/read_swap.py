from dan.buildq.runner.swap_fraction import swap_fraction
from dan.paths.env_name import env_name


def read_swap(ports) -> float:
    """The swap used fraction. CODETEAM_BUILDQ_LOAD_FILE stands in for the machine: its second whitespace-separated
    word is the fraction, 0.0 when absent; its first word is ignored. An unreadable file or a fraction that is not a
    number falls back to swap_fraction(ports.proc)."""
    path = ports.env.get(env_name("CODETEAM_BUILDQ_LOAD_FILE"))
    if path:
        try:
            words = ports.files.read_text(ports.expand(path)).split()
            return float(words[1]) if len(words) > 1 else 0.0
        except (OSError, ValueError):
            pass
    return swap_fraction(ports.proc)
