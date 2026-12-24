from dan.landing.shared.exit_on_term import exit_on_term


def proof_command(job, ports, *args, **kwargs):
    with ports.term_handlers(exit_on_term):
        return job(ports, *args, **kwargs)
