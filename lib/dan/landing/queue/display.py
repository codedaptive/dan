from dan.ports.landing import LandingPorts


def cmd_queue(team, a, *, ports: LandingPorts):
    """List the held squashes (held_squash_rows), or say the queue is empty."""
    for line in ports.held_squash_rows(team) or ["queue empty"]:
        print(line)
