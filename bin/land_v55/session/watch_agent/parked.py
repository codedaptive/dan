host: object  # set by bin/watch-agent before this file runs: its globals, read at call time

__all__ = ('PARKED', 'parked')

# An end_turn is not always the end. An agent that dispatched its own
# sub-agents or background work ends its turn to wait for them, and the
# harness wakes it when they return. Measured over 400 real runs: 29
# contained more than one end_turn, and the parked ones read "Six readers
# dispatched in parallel. Waiting for returns." / "Five still running;
# holding for the rest." Returning DONE there hands the caller a unit that
# is mid-task. This matters more on Opus 5.5, which ends turns on progress
# reports during long multi-part work.
PARKED = host.re.compile(
    r"(waiting (for|on)\b|holding for|still running|will resume|"
    r"resum(e|ing) (once|when)|until (it|they|the \w+) (return|finish))",
    host.re.I)


def parked(rec):
    """end_turn, but waiting on its own dispatched work -- not done."""
    return host.finished(rec) and bool(host.PARKED.search(host.text_of(rec)[-600:]))
