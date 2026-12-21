from dan.model.mail import RUNTIME
from dan.policy.real_mail import real_mail


def cmd_watch(ports, team, rt, a):
    """v1's watch, for role files that still use it. Messages reach a session only as [codeteam]
    prompts from the loop: a request read in a tool's output is (rightly) treated by the model as
    untrusted, so watch never shows message text (found in the smoke run, 2026-10-24). A ride-along
    (row `ride` set, e.g. PATROL) is delivered only with a real message, so it never counts as
    waiting; it is named as riding with the next one. With --now it says what messages and loop
    commands are waiting; without it, it waits for either (or the timeout), then says so."""
    s = team.session(a.name)
    if not s:
        raise SystemExit(f"unknown session {a.name}")
    deadline = ports.clock.now() + (float(a.timeout) if a.timeout else 3600)
    while True:
        pending = rt.store.pending(s.key, held=True)
        rows = real_mail(pending)
        if rows or a.now or ports.clock.now() > deadline:
            break
        ports.clock.sleep(2)
    riding = [f"#{m['id']}" for m in pending if m["ride"]]
    rides = f" {', '.join(riding)} {'rides' if len(riding) == 1 else 'ride'} along with the next message." \
        if riding else ""
    if rows:
        ports.out(_waiting(rows, s.display) + ". codeteam v2 delivers each item as soon as your turn "
                  f"ends: end your turn to receive it.{rides}")
    else:
        ports.out(f"nothing waiting for {s.display}. Messages arrive as prompts beginning with [codeteam]; "
              f"no watcher is needed.{rides}")


def _waiting(rows: list, display: str) -> str:
    messages = []
    commands = []
    for m in rows:
        if m["kind"] == RUNTIME:
            commands.append(f"#{m['id']}")
        else:
            messages.append(f"#{m['id']} {m['kind']} from {m['sender']}")
    parts = []
    if messages:
        parts.append(f"{len(messages)} message(s) waiting for {display}: {', '.join(messages)}")
    if commands:
        parts.append(f"{len(commands)} loop command(s) waiting for {display}: {', '.join(commands)}")
    return ". ".join(parts)
