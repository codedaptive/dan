import json


def heartbeat_age(ports, q):
    try:
        return ports.clock.now() - json.loads(ports.files.read_text(q.parent / "queue-runner.json"))["beat"]
    except (OSError, ValueError, KeyError, TypeError):
        return float("inf")
